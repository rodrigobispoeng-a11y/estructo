"""P.6c3 (D-158; D-270): posições das armaduras do muro de arrimo em L a partir da geometria e do arranjo, com as
regras de detalhamento do MuroCalc (`murocalc/detalhamento.py` e `murocalc/ancoragem.py`, repositório da família, só
leitura; D-41 e D-36 do app). Sem Qt.

P.6c3a (D-270, decisão do Eng. Rodrigo de 13/11/2026): o arranjo não é mais dado do modelador. É o resultado do
dimensionamento do muro no processamento (P.6c8) e entra aqui como parâmetro explícito (`MuroDados.arranjo`); o
documento de desenho grava o arranjo junto com o muro.

Escopo do primeiro corte (D-158): muro em L (L-INT e L-EXT), fuste reto ou trapezoidal, dente opcional, trecho isolado
com as pontas livres, fundação direta, sem contrafortes. Arranjo do item 8.77 do app (o padrão dele): a armadura
principal no cobrimento e a distribuição por dentro; verticais do fuste com dobra a 90° no topo até o cobrimento da face
oposta e pé em L na base; base em dois U (o de cima por dentro do de baixo); dente em estribo fechado.

Enquanto o P.6c8 não passa os esforços junto com o arranjo, a razão As,calc/As,ef é 1 em toda ancoragem e emenda, e
a tração da base é a presumida pelo app sem dimensionamento (face inferior na ponta, superior no talão): o lado
conservador, como o app faz sem o dimensionamento (REFERENCIA-MUROCALC, seção 3).

Convenções (as do MuroCalc, D-41):
- coordenadas da seção: x para o aterro, y para cima, origem na aresta inferior externa da base (as de `muros.py`);
  t ao longo do trecho a partir do vértice inicial;
- barra = polilinha do EIXO, com raio de dobramento pelo eixo r = D/2 + Ø/2 (D da Tab. 9.1 da NBR 6118:2023, ou da
  Tab. 9.2 no estribo); em cada dobra de ângulo θ a polilinha perde a tangente T = r·tan(θ/2) de cada lado e ganha o
  arco r·θ;
- comprimento de corte = Σ trechos retos (cada um para cima em cm) + Σ arcos, o total para cima em cm;
- quantidade n = ⌊(L − e0 − e1)/s⌋ + 1, com e = c + Ø/2 na ponta livre;
- distribuição em linhas corridas de barras de 12 m, emendadas por traspasse ℓ0t (9.5.2.2.1, α0t = 2,0: 100 % das
  barras emendadas na mesma seção);
- numeração N1, N2... na ordem fixa dos papéis; barras iguais (aço, Ø, forma, cotas, C; a face na base) levam o mesmo N
  (item 8.69 do app, D-201).
Unidades: m, mm (Ø), kg; os textos em cm.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.concreto import ancoragem as anc
from estructo.desenho.ferros import massa_linear
from estructo.modelo import muros as mu

BARRA_COMERCIAL = 12.0              # m (como o MuroCalc e o SapataCalc)
PONTA_GANCHO = {"45": 4.0, "90": 8.0}   # NBR 6118:2023, 9.4.2.3: ponta reta das barras, em Ø
# NBR 6118:2023, Tabela 9.1: pino de dobramento dos ganchos (em Ø), (Ø < 20, Ø ≥ 20)
PINO_GANCHO = {"CA-25": (4.0, 5.0), "CA-50": (5.0, 8.0), "CA-60": (6.0, None)}
ALFA_0T_TOTAL = 2.0                 # NBR 6118:2023, Tabela 9.4: mais de 50 % das barras emendadas na mesma seção
_TOL = 1e-9

ORDEM_PAPEIS = ("fuste_terra_longa", "fuste_terra_curta", "fuste_terra_arranque", "fuste_livre",
                "fuste_livre_arranque", "base_inferior", "base_superior", "dente", "dist_fuste_terra",
                "dist_fuste_livre", "dist_base_inferior", "dist_base_superior", "dist_dente", "bloco_feixe",
                "bloco_estribo")
ELEMENTO = {"fuste_terra_longa": "fuste", "fuste_terra_curta": "fuste", "fuste_terra_arranque": "fuste",
            "fuste_livre": "fuste", "fuste_livre_arranque": "fuste", "base_inferior": "base", "base_superior": "base",
            "dente": "dente", "bloco_feixe": "base", "bloco_estribo": "base"}
# faces com tração presumida sem o dimensionamento (D-41 do app)
TRACIONADAS_PADRAO = {("ponta", "inferior"), ("talão", "superior")}


# ------------------------------------------------------------------------------------------------- dados

@dataclass
class MuroDados:
    """Entrada do detalhamento de um trecho: a seção do `Muro`, o arranjo do dimensionamento (D-270), os materiais e os
    cobrimentos (m)."""
    muro: mu.Muro
    arranjo: mu.ArranjoMuro
    fck: float                      # MPa
    cobrimento_solo: float          # m, faces em contato com o solo (base, dente, face do aterro)
    cobrimento_livre: float         # m, face livre do fuste
    aco: str = "CA-50"
    gama_c: float = anc.GAMA_C
    gama_s: float = anc.GAMA_S
    # P.4e3c2 (D-386, recomendações adotadas): False aplica as regras de folga do 3D; True reproduz o detalhe do MuroCalc
    # (item 8.77 do app) como ele é, para a comparação com o app
    compativel_murocalc: bool = False
    # P.17m (pedido de 16/11/2026): cota absoluta do topo do fuste (m), a do edifício (`niveis.cotas_na_ocorrencia`), para
    # as marcas de nível da seção; None = muro avulso, sem cota (o desenho usa os níveis relativos ao topo da base)
    cota_topo: float | None = None


@dataclass
class PosicaoMuro:
    """Barras iguais de uma posição (m, mm). `perfil`/`raios`/`estacoes`: barra no plano da seção repetida ao longo do
    trecho; `linhas`: barras corridas ao longo do trecho, uma linha por ponto da seção."""
    papel: str
    descricao: str
    face: str
    phi: float
    espacamento: float
    quantidade: int
    comprimento: float              # m, de corte (pelo eixo, para cima em cm)
    comprimento_exato: float
    forma: str                      # reta | L | U | Z | estribo
    dimensoes_cm: list
    perfil: list | None = None
    raios: list | None = None
    estacoes: list | None = None
    linhas: list | None = None
    pecas_por_linha: int = 1
    traspasse: float | None = None
    ancoragem: dict | None = None
    avisos: list = field(default_factory=list)
    aco: str = "CA-50"
    N: str = ""

    @property
    def elemento(self) -> str:
        return ELEMENTO.get(self.papel, "distribuicao")

    @property
    def corrida(self) -> bool:
        return self.linhas is not None

    @property
    def comprimento_cm(self) -> int:
        return int(round(self.comprimento * 100))

    @property
    def massa(self) -> float:
        """kg, nominal (NBR 7480), sem perdas."""
        return self.quantidade * self.comprimento * massa_linear(self.phi)

    @property
    def rotulo(self) -> str:
        """Chamada como na prancha do app: "80 N1 Ø16 C/12,5 C=433" (o espaçamento de meio cm com a vírgula)."""
        esp = self.espacamento * 100
        meio = abs(esp * 2 - round(esp * 2)) < 1e-6 and abs(esp - round(esp)) > 1e-6
        esp_txt = f"{esp:.1f}".replace(".", ",") if meio else str(int(round(esp)))
        return f"{self.quantidade} {self.N} Ø{_bitola(self.phi)} C/{esp_txt} C={self.comprimento_cm}"


@dataclass
class DetalheTrecho:
    nome: str
    comprimento: float
    posicoes: list
    avisos: list
    pendencias: list
    estacas: list = field(default_factory=list)   # P.6c10: eixos das estacas ao longo do trecho (m), as duas linhas

    @property
    def massa(self) -> float:
        return sum(p.massa for p in self.posicoes)

    def resumo(self) -> list[tuple[str, float, float, float]]:
        """(aço, Ø, comprimento total m, massa kg) por bitola."""
        acc: dict = {}
        for p in self.posicoes:
            c, m = acc.get((p.aco, p.phi), (0.0, 0.0))
            acc[(p.aco, p.phi)] = (c + p.quantidade * p.comprimento, m + p.massa)
        return [(a, f, c, m) for (a, f), (c, m) in sorted(acc.items())]


def _bitola(phi: float) -> str:
    return f"{phi:g}".replace(".", ",")


def _br(v: float, casas: int = 1) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


# ------------------------------------------------------------------------------------------------- regras

def arred(x: float) -> float:
    """Medida de peça para cima em cm inteiros (m → m), como `detalhamento.arred` do app."""
    if not math.isfinite(x):
        raise ValueError(f"medida de peça não finita: {x}")
    return math.ceil(x * 100.0 - 1e-6) / 100.0


def boa_aderencia(inclinacao_graus: float, z: float | None = None, h: float | None = None) -> bool:
    """NBR 6118:2023, 9.3.1: boa com inclinação > 45°; horizontal em h < 60 cm até 30 cm da face inferior; h ≥ 60 cm a
    30 cm ou mais abaixo da face superior. Posição desconhecida: má (a favor da segurança)."""
    if inclinacao_graus > 45.0 + _TOL:
        return True
    if z is None or h is None:
        return False
    if h < 0.60 - _TOL:
        return z <= 0.30 + _TOL
    return h - z >= 0.30 - _TOL


def lb_minimo(lb: float, phi_mm: float) -> float:
    """NBR 6118:2023, 9.4.2.5 (m): ℓb,mín = máx(0,3·ℓb; 10Ø; 100 mm)."""
    return max(0.3 * lb, 10.0 * phi_mm / 1000.0, 0.10)


def lb_necessario(lb: float, phi_mm: float, alfa: float = 1.0, razao: float = 1.0) -> float:
    """NBR 6118:2023, 9.4.2.5 (m): ℓb,nec = α·ℓb·As,calc/As,ef ≥ ℓb,mín, a razão limitada a [0; 1]."""
    return max(alfa * lb * min(max(razao, 0.0), 1.0), lb_minimo(lb, phi_mm))


def alfa_gancho(cobrimento_normal: float, phi_mm: float) -> float:
    """NBR 6118:2023, 9.4.2.5: α = 0,7 com gancho e cobrimento normal ao plano do gancho ≥ 3Ø; senão 1,0."""
    return 0.7 if cobrimento_normal >= 3.0 * phi_mm / 1000.0 - _TOL else 1.0


def ponta_reta_gancho(phi_mm: float, tipo: str = "90") -> float:
    """NBR 6118:2023, 9.4.2.3 (m): ponta reta além da curva, 8Ø no gancho a 90°."""
    return PONTA_GANCHO[tipo] * phi_mm / 1000.0


def pino_dobramento(phi_mm: float, aco: str) -> float | None:
    """NBR 6118:2023, Tabela 9.1 (m): diâmetro do pino dos ganchos; None fora da tabela."""
    f = PINO_GANCHO.get(aco, (None, None))[0 if phi_mm < 20.0 else 1]
    return None if f is None else f * phi_mm / 1000.0


def pino_estribo(phi_mm: float, aco: str) -> float | None:
    """NBR 6118:2023, 9.4.6.1 e Tabela 9.2 (m): pino dos estribos, 3Ø até Ø 10; 10 < Ø < 20: 4Ø (CA-25) ou 5Ø (CA-50);
    Ø ≥ 20: 5Ø ou 8Ø; CA-60 só até Ø 10 (como `ancoragem.pino_estribo` do app, D-57 dele)."""
    if phi_mm <= 10.0 + 1e-9:
        f = 3.0
    elif phi_mm < 20.0:
        f = {"CA-25": 4.0, "CA-50": 5.0}.get(aco)
    else:
        f = {"CA-25": 5.0, "CA-50": 8.0}.get(aco)
    return None if f is None else f * phi_mm / 1000.0


def perna_gancho_estribo(phi_mm: float, tipo: str = "90") -> float:
    """NBR 6118:2023, 9.4.6.1 (m): ponta reta do gancho do estribo, máx(10Ø; 7 cm) a 90°, máx(5Ø; 5 cm) a 45°."""
    phi = phi_mm / 1000.0
    return max(10.0 * phi, 0.07) if tipo == "90" else max(5.0 * phi, 0.05)


def traspasse_tracao(lb: float, lb_nec: float, phi_mm: float) -> float:
    """NBR 6118:2023, 9.5.2.2.1 (m): ℓ0t = α0t·ℓb,nec ≥ máx(0,3·α0t·ℓb; 15Ø; 200 mm), com α0t = 2,0 (Tab. 9.4: todas
    as barras emendadas na mesma seção, hipótese conservadora do app, D-209 dele)."""
    a = ALFA_0T_TOTAL
    return max(a * lb_nec, max(0.3 * a * lb, 15.0 * phi_mm / 1000.0, 0.20))


def perfil(cantos, raios) -> dict:
    """Barra a partir da polilinha do eixo (vértices na interseção dos trechos retos) e do raio do eixo de cada vértice
    interior: {segmentos, pontos}; os segmentos alternam reta (entre tangentes) e dobra (θ, r, arco r·θ)."""
    pts = [(float(x), float(y)) for x, y in cantos]
    n = len(pts)
    if len(raios) != max(n - 2, 0):
        raise ValueError("um raio por vértice interior")
    un, trim, arc, ang = [], [0.0] * n, [0.0] * n, [0.0] * n
    for i in range(n - 1):
        dx, dy = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
        d = math.hypot(dx, dy)
        if d < _TOL:
            raise ValueError("vértices repetidos na barra")
        un.append((dx / d, dy / d, d))
    for i in range(1, n - 1):
        u, v = un[i - 1], un[i]
        th = math.acos(max(-1.0, min(1.0, u[0] * v[0] + u[1] * v[1])))
        ang[i], trim[i], arc[i] = th, raios[i - 1] * math.tan(th / 2.0), raios[i - 1] * th
    segs = []
    for i in range(n - 1):
        ux, uy, d = un[i]
        c = d - trim[i] - trim[i + 1]
        if c < -1e-9:
            raise ValueError("a dobra não cabe no trecho reto (tangentes se cruzam)")
        segs.append(dict(tipo="reta", comprimento=max(c, 0.0),
                         p0=(pts[i][0] + ux * trim[i], pts[i][1] + uy * trim[i]),
                         p1=(pts[i + 1][0] - ux * trim[i + 1], pts[i + 1][1] - uy * trim[i + 1])))
        if i + 1 < n - 1:
            segs.append(dict(tipo="dobra", angulo=math.degrees(ang[i + 1]), raio_eixo=raios[i],
                             comprimento=arc[i + 1], vertice=pts[i + 1]))
    return dict(segmentos=segs, pontos=pts)


def comprimento_corte(segs) -> float:
    """Σ retos para cima em cm + Σ arcos, o total para cima em cm (D-41 do app)."""
    return arred(sum(arred(s["comprimento"]) for s in segs if s["tipo"] == "reta")
                 + sum(s["comprimento"] for s in segs if s["tipo"] == "dobra"))


def _tipo_forma(segs) -> str:
    dobras = [s for s in segs if s["tipo"] == "dobra"]
    if not dobras:
        return "reta"
    if len(dobras) == 1:
        return "L"
    if len(dobras) > 2:
        return "estribo"
    retas = [s for s in segs if s["tipo"] == "reta"]
    u = (retas[0]["p1"][0] - retas[0]["p0"][0], retas[0]["p1"][1] - retas[0]["p0"][1])
    w = (retas[-1]["p1"][0] - retas[-1]["p0"][0], retas[-1]["p1"][1] - retas[-1]["p0"][1])
    return "U" if (u[0] * w[0] + u[1] * w[1]) < 0 else "Z"


def estacoes(L: float, s: float, c: float, phi_mm: float) -> tuple[list[float], list[str]]:
    """Eixos das barras ao longo do trecho de pontas livres: n = ⌊(L − 2e)/s⌋ + 1, e = c + Ø/2 (D-41 do app)."""
    e = c + phi_mm / 2000.0
    vao = L - 2 * e
    if vao < -_TOL:
        return [L / 2.0], [f"trecho de {_br(L, 3)} m curto demais para o espaçamento e os cobrimentos: uma barra a "
                           "meio do trecho"]
    n = int(math.floor(vao / s + 1e-9)) + 1
    return [e + k * s for k in range(n)], []


# ------------------------------------------------------------------------------------------------- contexto

class _Ctx:
    def __init__(self, d: MuroDados) -> None:
        m = d.muro
        self.d, self.m, self.arr = d, m, d.arranjo
        self.H, self.hb, self.B, self.a = float(m.altura), float(m.altura_base), float(m.largura_base), float(m.ponta)
        self.tb, self.tt = float(m.espessura_base), float(m.espessura_topo)
        self.cs, self.cl = float(d.cobrimento_solo), float(d.cobrimento_livre)
        self.aco = d.aco
        self.fd = self.arr.distribuicao.diametro / 1000.0
        self.lint = m.tipologia == "L-INT"
        self.compat = bool(d.compativel_murocalc)
        # P.6c10 (MuroCalc item 6.3b): com estacas, a base é o bloco e o estribo fechado dele fica no cobrimento; as
        # barras da base (os dois U, a distribuição e o pé das verticais) vão para dentro dele: cobrimento + Ø do estribo
        self.estacas = m.estacas
        est = self.arr.estribo_bloco if m.estacas is not None else None
        self.fe = est.diametro / 1000.0 if est is not None else 0.0
        # corridas da base: no bloco sobre estacas, as da viga longitudinal (`corrida_bloco`); senão, a distribuição
        self.corrida = (self.arr.corrida_bloco if m.estacas is not None else None) or self.arr.distribuicao
        self.fdb = self.corrida.diametro / 1000.0
        self.cb = self.cs + self.fe
        # D-386 item 5: o cobrimento é a distância da face à barra (NBR 6118:2023 7.4.7.2), na normal da face inclinada
        # do fuste; o recuo horizontal é d/cos θ = d·√(1 + i²) (no app, d)
        inc = (self.tb - self.tt) / (self.H - self.hb)
        self.k_inc = 1.0 if self.compat else math.hypot(1.0, inc)
        self.avisos: list[str] = []
        self.pend: list[str] = []

    def x_face_aterro(self, y: float) -> float:
        """x da face do aterro do fuste na cota y (hb ≤ y ≤ H): linear entre a + t_base e a + t_topo (D-08 do app)."""
        return self.a + self.tb - (self.tb - self.tt) * (y - self.hb) / (self.H - self.hb)

    def y_dobra_livre(self) -> float:
        """Cota do eixo da dobra do topo da face livre: por baixo da do aterro; fora do modo do MuroCalc, a_h abaixo
        dela (D-386 item 2; a_h, a folga horizontal de 18.3.2.2, mais conservadora que a vertical)."""
        fT, fL = self.arr.fuste_aterro.diametro / 1000.0, self.arr.fuste_livre.diametro / 1000.0
        y = self.H - self.cl - fT - fL / 2
        return y if self.compat else y - _folga_livre(max(fT, fL))

    def x_aterro(self, y: float, d: float) -> float:
        """x do ponto a d (m, na normal) da face do aterro na cota y; no modo do MuroCalc, d na horizontal."""
        return self.x_face_aterro(y) - d * self.k_inc

    def pino(self, phi_mm: float) -> float:
        D = pino_dobramento(phi_mm, self.aco)
        if D is None:
            D = 8.0 * phi_mm / 1000.0
            self.avisos.append(f"Ø{_bitola(phi_mm)} sem pino na Tab. 9.1 para o {self.aco}: adotado D = 8Ø (hipótese "
                               "conservadora, D-41 do MuroCalc)")
        return D

    def lb(self, phi_mm: float, boa: bool = True) -> float:
        """NBR 6118:2023, 9.4.2.4 (m), por `concreto.ancoragem.lb` (fbd de 9.3.2.1)."""
        return anc.lb(self.d.fck, phi_mm, self.aco, boa, self.d.gama_c, self.d.gama_s) / 1000.0

    def pos(self, papel, descricao, face, phi_mm, espacamento, cantos, raios, ts, avisos=None, **extra) -> PosicaoMuro:
        pf = perfil(cantos, raios)
        segs = pf["segmentos"]
        return PosicaoMuro(papel=papel, descricao=descricao, face=face, phi=phi_mm, espacamento=espacamento,
                           quantidade=len(ts), comprimento=comprimento_corte(segs),
                           comprimento_exato=sum(s["comprimento"] for s in segs), forma=_tipo_forma(segs),
                           dimensoes_cm=[math.ceil(s["comprimento"] * 100 - 1e-6) for s in segs if s["tipo"] == "reta"],
                           perfil=[list(p) for p in pf["pontos"]], raios=list(raios), estacoes=list(ts),
                           avisos=list(avisos or []), aco=self.aco, **extra)


def _gancho_ou_pe(ctx: _Ctx, phi_mm: float, razao: float, lv: float, disp_pe: float, boa: bool = True) -> dict:
    """Item 4.7 do app: (a) gancho a 90° se ℓb,nec (α = 0,7 com cobrimento ≥ 3Ø) cabe no trecho reto ℓv até a curva;
    senão (b) pé longo com α = 1 e a perna contada: pé = máx(8Ø; ℓb,nec − ℓv) ≤ disponível (Bastos, Ancoragem, 2024)."""
    lb = ctx.lb(phi_mm, boa)
    ag = alfa_gancho(min(ctx.cs, ctx.cl), phi_mm)
    nec_g = lb_necessario(lb, phi_mm, ag, razao)
    nec_1 = lb_necessario(lb, phi_mm, 1.0, razao)
    ponta = ponta_reta_gancho(phi_mm, "90")
    if lv > _TOL and nec_g <= lv + _TOL:
        forma, pe = "gancho", ponta
    else:
        forma, pe = "pe", max(ponta, nec_1 - max(lv, 0.0))
    return dict(forma=forma, pe=pe, lb=lb, lb_nec=nec_g if forma == "gancho" else nec_1,
                ok=lv > _TOL and pe <= disp_pe + _TOL, lv=lv, disp_pe=disp_pe, alfa=ag)


# ------------------------------------------------------------------------------------------------- fuste

def ancoragem_fuste_base(ctx: _Ctx) -> dict:
    """Item 4.7 do app (D-36), com As,calc/As,ef = 1: a vertical da face do aterro no cobrimento (item 8.77,
    x = a + t_base − c − Ø/2) com o pé sobre a malha inferior (y_pe = c + Ø_dist + Ø_base,inf + Ø/2); gancho a 90° do
    pino da Tab. 9.1 com o trecho reto ℓv = h − y_pe − r; pé para o talão no L-INT e para a ponta no L-EXT."""
    bar = ctx.arr.fuste_aterro
    phi_mm = bar.diametro
    phi = phi_mm / 1000.0
    fbb = ctx.arr.base_inferior.diametro / 1000.0
    D = pino_dobramento(phi_mm, ctx.aco)
    if D is None:
        return dict(ok=None, geometria=None, motivo=f"Ø{_bitola(phi_mm)} sem pino na Tab. 9.1")
    r = D / 2 + phi / 2
    x_barra = ctx.x_aterro(ctx.hb, ctx.cs + phi / 2)
    y_pe = ctx.cb + ctx.fdb + fbb + phi / 2
    lv = ctx.hb - y_pe - r
    if ctx.lint:
        sentido, lado = 1.0, "talão"
        pe_disp = (ctx.B - ctx.cs) - (x_barra + r)
    else:
        sentido, lado = -1.0, "ponta"
        pe_disp = (x_barra - r) - ctx.cs
    boa = boa_aderencia(90.0) and boa_aderencia(0.0, y_pe, ctx.hb)
    lb = ctx.lb(phi_mm, boa)
    ag = alfa_gancho(min(ctx.cs, ctx.cl), phi_mm)
    nec_g = lb_necessario(lb, phi_mm, ag, 1.0)
    nec_1 = lb_necessario(lb, phi_mm, 1.0, 1.0)
    ponta = ponta_reta_gancho(phi_mm, "90")
    cabe_curva = lv > _TOL
    if cabe_curva and nec_g <= lv + _TOL:
        forma, pe = "gancho", ponta
    else:
        forma, pe = "pe", max(ponta, nec_1 - max(lv, 0.0))
    ok = cabe_curva and pe <= pe_disp + _TOL
    return dict(ok=ok, forma=forma, pe=pe, lb=lb, lb_nec=nec_g if forma == "gancho" else nec_1, lv=lv,
                pe_disponivel=pe_disp, D=D, raio_eixo=r, x_barra=x_barra, y_pe=y_pe, sentido=sentido, lado_pe=lado,
                geometria=True, cabe_curva=cabe_curva,
                norma="NBR 6118:2023, 9.4.2.3/Tab. 9.1, 9.4.2.4, 9.4.2.5; D-36 do MuroCalc")


DMAX_AGREGADO = 0.019              # m, brita 1 (D-151), para a folga livre entre barras paralelas (NBR 6118:2023 18.3.2.2)
FOLGA_CORDA = 0.001                # m, além da tangência com o arco de uma dobra (o detector mede o arco em cordas)


def _folga_livre(phi: float) -> float:
    """a_h = máx(2 cm; Ø; 1,2·dmax), m (NBR 6118:2023 18.3.2.2)."""
    return max(0.02, phi, 1.2 * DMAX_AGREGADO)


def _zona_u_inferior(ctx: _Ctx, phi: float) -> float:
    """Meia largura (m) da zona em volta de cada estação do U de baixo em que a vertical (com a espera um Ø ao lado,
    no 3D) fica perto demais dele: a parte em planta de a_h + (Ø + Ø_i)/2 descontado o desnível do pé até o eixo do U
    (no L-EXT a vertical e o ramo do U estão no mesmo x: desnível 0), + Ø; a_h de 18.3.2.2 (D-386 item 3)."""
    fb = ctx.arr.base_inferior.diametro / 1000.0
    dy = (ctx.fdb + (fb + phi) / 2) if ctx.lint else 0.0
    return math.sqrt(max(0.0, (_folga_livre(phi) + (phi + fb) / 2) ** 2 - dy ** 2)) + phi


def _escreve_no_rotulo(s: float) -> bool:
    """O rótulo da prancha escreve o espaçamento em cm inteiro ou meio cm (`PosicaoMuro.rotulo`)."""
    return abs(s * 200 - round(s * 200)) < 1e-6


def _verticais_meio_passo(ctx: _Ctx, L: float, s: float, phi_mm: float) -> tuple[float, list, list]:
    """D-387 (recomendação adotada, 15/11/2026): as verticais do fuste no espaçamento do U de cima, com meio passo de
    defasagem, para nunca cair no plano dele. Candidatos a s', do maior para o menor, todos ≤ s (As por metro não
    diminui): os múltiplos k·s_U ≤ s e as frações s_U/m com m ímpar (com m par, s_U/2 + k·s_U/m cai numa estação do U),
    só os que o rótulo escreve (cm inteiro ou meio) e ≥ s/2 (no máximo o dobro do aço). Estações em t0 + s_U/2 + j·s' (t0, a 1ª estação do U de cima),
    de e a L − e (e = c + Ø/2 da face livre); fica o primeiro candidato que dá pelo menos as ⌊(L − 2e)/s⌋ + 1 barras do
    c/s no trecho. Sem candidato, o c/s como no MuroCalc, com aviso. As que caem na zona do U de baixo
    (`_zona_u_inferior`) ficam, com aviso. Devolve (s', estações, avisos)."""
    phi = phi_mm / 1000.0
    sup = ctx.arr.base_superior
    s_u = sup.espacamento
    e = ctx.cl + phi / 2
    n0 = int(math.floor((L - 2 * e) / s + 1e-9)) + 1
    cands = [s_u * k for k in range(int(math.floor(s / s_u + 1e-9)), 0, -1)]
    cands += [s_u / m for m in range(3, 10, 2) if s_u / m <= s + _TOL]
    escolha = None
    origem = estacoes(L, s_u, ctx.cs, sup.diametro)[0][0] + s_u / 2
    for s2 in (c for c in cands if _escreve_no_rotulo(c) and c >= s / 2 - _TOL):
        t0 = origem - math.floor((origem - e) / s2 + 1e-9) * s2
        n = int(math.floor((L - e - t0) / s2 + 1e-9)) + 1
        if n >= max(n0, 1):
            escolha = (s2, [t0 + k * s2 for k in range(n)])
            break
    if escolha is None:
        ts, av = estacoes(L, s, ctx.cl, phi_mm)
        return s, ts, av + ["sem espaçamento compatível com o U de cima que mantenha a quantidade do c/s; c/s do "
                            "dimensionamento, como no MuroCalc (D-387)"]
    s2, ts = escolha
    av = []
    if abs(s2 - s) > _TOL:
        av.append(f"espaçamento {_br(s2 * 100)} cm (o do U de cima da base, múltiplo ou fração dele, D-387) no lugar de "
                  f"{_br(s * 100)} cm do dimensionamento")
    r = _zona_u_inferior(ctx, phi)
    inf = estacoes(L, ctx.arr.base_inferior.espacamento, ctx.cs, ctx.arr.base_inferior.diametro)[0]
    presas = sum(any(abs(t - o) < r - _TOL for o in inf) for t in ts)
    if presas:
        av.append(f"{presas} estação(ões) perto do plano do U de baixo da base (D-386, D-387)")
    return s2, ts, av


def _fuste(ctx: _Ctx, L: float, posicoes: list) -> None:
    bar = ctx.arr.fuste_aterro
    phi, phi_mm, s = bar.diametro / 1000.0, bar.diametro, bar.espacamento
    hb, H = ctx.hb, ctx.H
    bb = ctx.arr.base_inferior.diametro / 1000.0
    a_anc = ancoragem_fuste_base(ctx)
    xb = ctx.x_aterro(hb, ctx.cs + phi / 2)
    y_pe = ctx.cb + ctx.fdb + bb + phi / 2
    # item 8.77 do app: a barra que chega ao topo dobra a 90° e segue até o cobrimento da face livre
    y_tt, x_tt = H - ctx.cl - phi / 2, ctx.a + ctx.cl + phi / 2
    rr_t = ctx.pino(phi_mm) / 2 + phi / 2
    inclinado = abs(ctx.tb - ctx.tt) > 1e-9           # fuste trapezoidal: a barra segue a face inclinada

    def x_bar(y):
        return ctx.x_aterro(y, ctx.cs + phi / 2)

    def inclina(cantos, raios):
        if not inclinado:
            return cantos, raios
        y0 = cantos[0][1]
        if cantos[1][1] < hb - 1e-6:
            return [(x_bar(y0), y0), (xb, hb)] + cantos[1:], [rr_t] + raios
        return [(x_bar(y0), y0)] + cantos[1:], raios

    dobra_cabe = abs(x_bar(y_tt) - x_tt) >= rr_t + 1e-9
    if not dobra_cabe:
        ctx.pend.append(f"Fuste face do aterro: a dobra a 90° do topo (Ø{_bitola(phi_mm)}, raio {_br(rr_t * 100)} cm) "
                        "não cabe na espessura do fuste; barra detalhada reta até o topo (NBR 6118:2023, 9.4.2.3).")

    def com_topo(cantos, raios):
        if dobra_cabe and cantos[0][1] >= y_tt - 1e-6:
            return [(x_tt, y_tt), (x_bar(y_tt), y_tt)] + cantos[1:], [rr_t] + raios
        return cantos, raios

    if ctx.compat:
        ts, av = estacoes(L, s, ctx.cl, phi_mm)
    else:
        s, ts, av = _verticais_meio_passo(ctx, L, s, phi_mm)
    ctx.avisos += [f"fuste face do aterro: {x}" for x in av]
    arranque = ctx.arr.emenda == "Arranque"
    if a_anc.get("geometria") and a_anc["cabe_curva"]:
        rr, pe, sentido = a_anc["raio_eixo"], a_anc["pe"], a_anc["sentido"]
        info = {k: a_anc[k] for k in ("forma", "pe", "lb", "lb_nec", "lv", "ok", "pe_disponivel", "D", "raio_eixo",
                                       "lado_pe", "norma")}

        def topo_base(y_topo):
            return [(xb, y_topo), (xb, y_pe), (xb + sentido * (rr + pe), y_pe)], [rr]
        if not a_anc["ok"]:
            ctx.pend.append(f"Fuste face do aterro: pé necessário {_br(pe * 100)} cm > disponível "
                            f"{_br(a_anc['pe_disponivel'] * 100)} cm na base (aumentar h da base ou usar Ø menor).")
    else:
        info = None
        y_fim = ctx.cs + ctx.fdb + bb

        def topo_base(y_topo):
            return [(xb, y_topo), (xb, y_fim)], []
        ctx.pend.append("Fuste face do aterro: a curva do gancho não cabe na base; barra detalhada reta até a malha "
                        "inferior (aumentar h da base ou usar Ø menor).")
    # comprimentos acima do topo da base (item 4.7 do app): a longa até o topo menos o cobrimento livre; a curta na
    # altura de corte informada, nunca abaixo do traspasse do arranque
    lb_e = ctx.lb(phi_mm, True)
    l0t = traspasse_tracao(lb_e, lb_necessario(lb_e, phi_mm, 1.0, 1.0), phi_mm)
    longa = (H - hb) - ctx.cl
    curta = ctx.arr.altura_corte
    if curta is not None and arranque:
        curta = max(curta, l0t)
    ts_long, ts_curta = (ts[0::2], ts[1::2]) if curta is not None else (ts, [])

    def faz(papel, desc, acima, ts_x, reto=False):
        if not ts_x:
            return
        if reto:
            cantos, raios = [(xb, hb + acima), (xb, hb)], []
        else:
            cantos, raios = topo_base(hb + acima)
        cantos, raios = inclina(cantos, raios)
        if papel != "fuste_terra_arranque":
            cantos, raios = com_topo(cantos, raios)
        posicoes.append(ctx.pos(papel, desc, "terra", phi_mm, s, cantos, raios, ts_x,
                                ancoragem=info if not reto else None))

    if arranque:
        faz("fuste_terra_longa", "Fuste, face do aterro, barra longa (reta, traspasse com o arranque)", longa,
            ts_long, reto=True)
        if curta is not None:
            faz("fuste_terra_curta", "Fuste, face do aterro, barra curta (reta, traspasse com o arranque)", curta,
                ts_curta, reto=True)
        faz("fuste_terra_arranque", "Fuste, face do aterro, arranque (espera ancorada na base)", l0t, ts)
        posicoes[-1].traspasse = l0t
    else:
        faz("fuste_terra_longa", "Fuste, face do aterro, barra longa (da base ao topo)", longa, ts_long)
        if curta is not None:
            faz("fuste_terra_curta", "Fuste, face do aterro, barra curta (cortada na altura)", curta, ts_curta)
    _fuste_livre(ctx, L, posicoes)


def _fuste_livre(ctx: _Ctx, L: float, posicoes: list) -> None:
    """Item 8.77d do app: na face livre, arranque em L ancorado na base e a barra do fuste do topo da base ao topo, com a
    dobra a 90° por baixo da do aterro, emendados por traspasse ℓ0t (α0t = 2,0)."""
    bar = ctx.arr.fuste_livre
    phi, phi_mm, s = bar.diametro / 1000.0, bar.diametro, bar.espacamento
    hb, H = ctx.hb, ctx.H
    bb = ctx.arr.base_inferior.diametro / 1000.0
    xf = ctx.a + ctx.cl + phi / 2
    if ctx.compat:
        ts, av = estacoes(L, s, ctx.cl, phi_mm)
    else:
        s, ts, av = _verticais_meio_passo(ctx, L, s, phi_mm)
    ctx.avisos += [f"fuste face livre: {x}" for x in av]
    y_ponta_reta = ctx.cs + ctx.fdb + bb                 # apoiada na malha inferior
    lb = ctx.lb(phi_mm, True)
    D = ctx.pino(phi_mm)
    rr = D / 2 + phi / 2
    y_pe = y_ponta_reta + phi / 2
    sf = -1.0 if ctx.lint else 1.0                      # pé oposto ao da face do aterro
    if sf < 0 and (xf - rr) - ctx.cs < -_TOL:           # sem ponta para o pé: vira para dentro (pedido de 05/11 no app)
        sf = 1.0
    lv = hb - y_pe - rr
    disp = ((xf - rr) - ctx.cs) if sf < 0 else ((ctx.B - ctx.cs) - (xf + rr))
    g = _gancho_ou_pe(ctx, phi_mm, 1.0, lv, disp)
    cantos = [(xf, y_pe), (xf + sf * (rr + g["pe"]), y_pe)]
    info = dict(forma=g["forma"], pe=g["pe"], lv=lv, ok=g["ok"], D=D, raio_eixo=rr, lb=lb, lb_nec=g["lb_nec"],
                lado_pe="ponta" if sf < 0 else "talão", norma="NBR 6118:2023, 9.4.2.4/9.4.2.5; razão 1 (D-41 do app)")
    if not g["ok"]:
        ctx.pend.append(f"Fuste face livre: ancoragem na base não cabe (pé necessário {_br(g['pe'] * 100)} cm, "
                        f"disponível {_br(max(disp, 0) * 100)} cm).")
    y_t = ctx.y_dobra_livre()
    x_t = ctx.x_face_aterro(H) - ctx.cs - phi / 2
    if not ctx.compat:
        # D-386 item 2: a ponta para antes da dobra do topo da vertical do aterro (no início do arco dela), por baixo do
        # trecho reto da dobra, em vez de ir até o cobrimento da face do aterro
        fT = ctx.arr.fuste_aterro.diametro / 1000.0
        y_tt = H - ctx.cl - fT / 2
        x_tt = ctx.x_aterro(y_tt, ctx.cs + fT / 2)
        r_t = ctx.pino(ctx.arr.fuste_aterro.diametro) / 2 + fT / 2
        x_t = min(x_t, x_tt - r_t)
        if x_t - xf < rr + _TOL:
            ctx.pend.append("Fuste face livre: a dobra do topo não cabe antes da dobra da face do aterro; mantida até o "
                            "cobrimento da face do aterro (D-386).")
            x_t = ctx.x_aterro(H, ctx.cs + phi / 2)
    l0t = traspasse_tracao(lb, lb_necessario(lb, phi_mm, 1.0, 1.0), phi_mm)
    posicoes.append(ctx.pos("fuste_livre", "Fuste, face livre (do topo da base ao topo, traspasse com o arranque)",
                            "livre", phi_mm, s, [(x_t, y_t), (xf, y_t), (xf, hb)], [rr], ts))
    p = ctx.pos("fuste_livre_arranque", "Fuste, face livre, arranque (espera ancorada na base)", "livre", phi_mm, s,
                [(xf, hb + l0t)] + cantos, [rr], ts, ancoragem=info)
    p.traspasse = l0t
    posicoes.append(p)


# ------------------------------------------------------------------------------------------------- base e dente

def _base_u(ctx: _Ctx, L: float, posicoes: list) -> None:
    """Item 8.77 do app: base da fundação direta em dois U. O de baixo no cobrimento, ramos até o cobrimento de cima; o
    de cima com os ramos por dentro dos do de baixo, descendo até a dobra dele. Ancoragem de cada extremo tracionado
    (ponta embaixo, talão em cima, sem o dimensionamento): gancho a 90° com ℓb,nec (α = 0,7) da face do fuste até o
    início da curva."""
    hb, B, a, tb, c = ctx.hb, ctx.B, ctx.a, ctx.tb, ctx.cb
    fi, fs = ctx.arr.base_inferior.diametro / 1000.0, ctx.arr.base_superior.diametro / 1000.0
    feixe = _plano_feixe(ctx, L)
    for papel, bar, face in (("base_inferior", ctx.arr.base_inferior, "inferior"),
                             ("base_superior", ctx.arr.base_superior, "superior")):
        phi, phi_mm, s = bar.diametro / 1000.0, bar.diametro, bar.espacamento
        if face == "inferior":
            y, x_l, y_ramo = c + fi / 2, c + fi / 2, hb - c - fi / 2
        else:
            r_i = ctx.pino(ctx.arr.base_inferior.diametro) / 2 + fi / 2
            y, x_l, y_ramo = hb - c - fs / 2, c + fi + fs / 2, c + fi / 2 + r_i
        x_r = B - x_l
        rr = ctx.pino(phi_mm) / 2 + phi / 2
        ts, av = estacoes(L, s, ctx.cs, phi_mm)
        ctx.avisos += [f"base {face}: {x}" for x in av]
        if feixe:
            # bloco sobre estacas (arranjo do Eng. Rodrigo, 17/11/2026): os U de baixo e de cima só no alinhamento das
            # estacas, em feixe de `feixe_estaca` barras sobre cada uma (MuroCalc item 6.3b, D-57 do app; NBR
            # 6118:2023, 22.7.4.1.1); entre um conjunto de estacas e outro, só o estribo fechado (`_estribo_bloco`)
            ts = list(feixe["ts"])
        boa = boa_aderencia(0.0, y, hb)
        ramo = abs(y_ramo - y) - rr
        if ramo < ponta_reta_gancho(phi_mm, "90") - _TOL:
            ctx.pend.append(f"Base {face}: ramo do U de {_br(max(ramo, 0) * 100)} cm, menor que a ponta reta de 8Ø "
                            "(NBR 6118:2023, 9.4.2.3); aumentar a altura da base.")
        ancs = {}
        for console, x_crit, x_leg in (("ponta", a, x_l), ("talão", a + tb, x_r)):
            balanco = a if console == "ponta" else B - a - tb
            if balanco <= _TOL or (console, face) not in TRACIONADAS_PADRAO:
                continue
            lb = ctx.lb(phi_mm, boa)
            ag = alfa_gancho(min(ctx.cs, ctx.cl), phi_mm)
            nec_g = lb_necessario(lb, phi_mm, ag, 1.0)
            tang = abs(x_crit - x_leg) - rr
            ok = nec_g <= tang + _TOL
            ancs[console] = dict(forma="gancho", ok=ok, lb=lb, lb_nec=nec_g, alfa=ag, reto_ate_curva=tang)
            if not ok:
                ctx.pend.append(f"Base {face}, extremo da {console}: ancoragem não cabe (ℓb,nec = "
                                f"{_br(nec_g * 100)} cm, reto disponível {_br(max(tang, 0) * 100)} cm).")
        desc = f"Base, U {'de baixo' if face == 'inferior' else 'de cima'} (de ponta a talão, ramos até a face oposta)"
        cantos = [(x_l, y_ramo), (x_l, y), (x_r, y), (x_r, y_ramo)]
        if feixe:
            desc = (f"Bloco, U {'de baixo' if face == 'inferior' else 'de cima'} em feixe de {feixe['n']} barras sobre "
                    "cada estaca (faixa de 1,2 Ø da estaca)")
        if ts:
            posicoes.append(ctx.pos(papel, desc, face, phi_mm, s, cantos, [rr, rr], ts, ancoragem=ancs))


def _dente(ctx: _Ctx, L: float, posicoes: list) -> None:
    """Item 8.77 do app: dente em estribo fechado no cobrimento, do fundo do dente até abaixo do U de cima e da
    distribuição dele, com os ramos por dentro dos ramos dos U; estribos a meio passo do U de baixo. Ancoragem do
    ramo tracionado: do fundo da base até o início da dobra de cima (α = 0,7 com cobrimento ≥ 3Ø, 9.4.2.5).

    Forma (pedido do Eng. Rodrigo, 23/11/2026: «o estribo deve ser idêntico ao estribo padrão de vigas»): o estribo
    fechado das vigas, com os dois ganchos a 135° no canto de cima à esquerda, voltados para dentro a 45° (NBR 6118:2023,
    9.4.6.1: ponta reta máx(5Ø; 5 cm); pino da Tab. 9.2). Antes: fecho com dois ganchos a 90° descendo no meio do lado de
    cima, trespassados de 2Ø (MuroCalc)."""
    m = ctx.m
    if not m.dente:
        return
    bar = ctx.arr.dente
    if bar is None:
        ctx.pend.append("Dente sem armadura informada: informe Ø e espaçamento do dente para gerar a posição.")
        return
    hb, hd, w, px = ctx.hb, float(m.dente_altura), float(m.dente_largura), float(m.dente_posicao)
    phi, phi_mm, s = bar.diametro / 1000.0, bar.diametro, bar.espacamento
    D = pino_estribo(phi_mm, ctx.aco) or ctx.pino(phi_mm)
    rr = D / 2 + phi / 2
    leg = perna_gancho_estribo(phi_mm, "45")       # gancho a 135° do estribo de viga: máx(5Ø; 5 cm), 9.4.6.1
    fi, fs = ctx.arr.base_inferior.diametro / 1000.0, ctx.arr.base_superior.diametro / 1000.0
    x0 = max(px + ctx.cs + phi / 2, ctx.cs + fi + fs + phi / 2)
    x1 = min(px + w - ctx.cs - phi / 2, ctx.B - ctx.cs - fi - fs - phi / 2)
    y0, y1 = -hd + ctx.cs + phi / 2, hb - ctx.cs - fs - ctx.fdb - phi / 2
    if x1 - x0 < 4.0 * rr + _TOL:
        ctx.pend.append("Dente: largura pequena demais para o estribo fechado (cobrimento, Ø e pino adotados).")
        return
    ts, av = estacoes(L, s, ctx.cs, phi_mm)
    meio = ctx.arr.base_inferior.espacamento / 2
    ts = [t + meio for t in ts if t + meio <= L - ctx.cs - phi / 2 + _TOL]
    ctx.avisos += [f"dente: {x}" for x in av]
    lb = ctx.lb(phi_mm, True)
    ag = alfa_gancho(ctx.cs, phi_mm)
    nec = lb_necessario(lb, phi_mm, ag, 1.0)
    lv = y1 - rr
    ok = nec <= lv + _TOL
    if not ok:
        ctx.pend.append(f"Dente: ancoragem do estribo na base não cabe (ℓb,nec = {_br(nec * 100)} cm, trecho na base "
                        f"{_br(lv * 100)} cm).")
    # os ganchos saem do canto de cima à esquerda a 45° para dentro; o vértice do gancho fica a T + ponta do canto,
    # T = r·tan(135°/2) (tangente da dobra), para o trecho reto ser a ponta da norma
    k = (rr * math.tan(math.radians(135.0) / 2.0) + leg) / math.sqrt(2.0)
    canto, gancho = (x0, y1), (x0 + k, y1 - k)
    cantos = [gancho, canto, (x0, y0), (x1, y0), (x1, y1), canto, gancho]
    info = dict(forma="estribo fechado de viga", lb=lb, lb_nec=nec, alfa=ag, lv=lv, ok=ok, D=D, raio_eixo=rr,
                ponta_reta=leg, gancho=135.0,
                norma="NBR 6118:2023, 9.4.2.4/9.4.2.5, 9.4.6.1 e Tab. 9.2; item 8.77 do MuroCalc")
    posicoes.append(ctx.pos("dente", "Dente, estribo fechado (do fundo do dente ao topo da base)", "ponta", phi_mm, s,
                            cantos, [rr] * 5, ts, ancoragem=info))


# ------------------------------------------------------------------------------------------------- distribuição

def _linhas(ctx: _Ctx, papel: str, desc: str, face: str, pontos: list, L: float, c_ext: float, boa: bool,
            posicoes: list, bar=None) -> None:
    """Barras longitudinais, uma linha por ponto da seção, de c a L − c (pontas livres); linha maior que a barra de
    12 m em peças com traspasse ℓ0t (9.5.2.2.1, α0t = 2,0)."""
    bar = bar or ctx.arr.distribuicao
    phi_mm, s = bar.diametro, bar.espacamento
    if not pontos:
        return
    lb = ctx.lb(phi_mm, boa)
    l0t = traspasse_tracao(lb, lb_necessario(lb, phi_mm, 1.0, 1.0), phi_mm)
    Ll = L - 2 * c_ext
    if Ll <= _TOL:
        ctx.avisos.append(f"{desc}: trecho curto demais para a distribuição longitudinal")
        return
    n_pec = 1 if Ll <= BARRA_COMERCIAL + _TOL else int(math.ceil((Ll - l0t) / (BARRA_COMERCIAL - l0t) - 1e-9))
    unit = (Ll + (n_pec - 1) * l0t) / n_pec
    C = arred(unit)
    avisos = []
    if n_pec > 1:
        avisos.append(f"linha de {_br(Ll, 2)} m > barra comercial de {BARRA_COMERCIAL:g} m: {n_pec} peças por linha "
                      f"com traspasse ℓ0t = {_br(l0t * 100)} cm (NBR 6118:2023, 9.5.2.2.1; α0t = 2,0)")
    posicoes.append(PosicaoMuro(papel=papel, descricao=desc, face=face, phi=phi_mm, espacamento=s,
                                quantidade=len(pontos) * n_pec, comprimento=C, comprimento_exato=unit, forma="reta",
                                dimensoes_cm=[int(round(C * 100))], linhas=[list(p) for p in pontos],
                                pecas_por_linha=n_pec, traspasse=l0t, avisos=avisos, aco=ctx.aco,
                                ancoragem=dict(l0t=l0t, lb=lb, boa=boa)))


def _distribuicao(ctx: _Ctx, L: float, posicoes: list) -> None:
    """Item 8.77 do app: a distribuição por dentro das verticais (abaixo das duas dobras do topo) e por dentro dos dois U
    da base; no fuste, má aderência (a favor da segurança); no dente, por dentro do estribo."""
    hb, H, B = ctx.hb, ctx.H, ctx.B
    s, fd = ctx.arr.distribuicao.espacamento, ctx.fd
    fT, fL = ctx.arr.fuste_aterro.diametro / 1000.0, ctx.arr.fuste_livre.diametro / 1000.0
    y0 = H - ctx.cl - fT - fL - fd / 2
    if not ctx.compat:
        # D-386 item 1: a linha de cima abaixo do início das dobras do topo (o arco não invade a distribuição)
        r_t = ctx.pino(ctx.arr.fuste_aterro.diametro) / 2 + fT / 2
        r_l = ctx.pino(ctx.arr.fuste_livre.diametro) / 2 + fL / 2
        y_l = ctx.y_dobra_livre()
        y0 = min(y0, (H - ctx.cl - fT / 2) - r_t - FOLGA_CORDA, y_l - r_l - FOLGA_CORDA)
    n = int(math.floor((y0 - hb) / s + 1e-9)) + 1
    ys = [y0 - k * s for k in range(max(n, 0))]
    _linhas(ctx, "dist_fuste_terra", "Distribuição do fuste, face do aterro", "terra",
            [(ctx.x_aterro(y, ctx.cs + fT + fd / 2), y) for y in ys], L, ctx.cl, False, posicoes)
    _linhas(ctx, "dist_fuste_livre", "Distribuição do fuste, face livre", "livre",
            [(ctx.a + ctx.cl + fL + fd / 2, y) for y in ys], L, ctx.cl, False, posicoes)
    fi, fs = ctx.arr.base_inferior.diametro / 1000.0, ctx.arr.base_superior.diametro / 1000.0
    cb = ctx.cb
    s_b, fd_b = ctx.corrida.espacamento, ctx.fdb
    x0 = cb + fi + fs + fd_b / 2
    if not ctx.compat:
        # D-386 item 1: a primeira e a última linha da base depois das dobras dos dois U (fora do arco)
        r_i = ctx.pino(ctx.arr.base_inferior.diametro) / 2 + fi / 2
        r_s = ctx.pino(ctx.arr.base_superior.diametro) / 2 + fs / 2
        x0 = max(x0, cb + fi / 2 + r_i + FOLGA_CORDA, cb + fi + fs / 2 + r_s + FOLGA_CORDA)
    nb = int(math.floor((B - 2 * x0) / s_b + 1e-9)) + 1
    xs = [x0 + k * s_b for k in range(max(nb, 0))]
    if not ctx.compat and xs and (B - x0) - xs[-1] > 1e-3:
        # regra do Eng. Rodrigo (16/11/2026): sempre um ferro de amarração na quina; se o espaçamento não termina na
        # quina, entra uma linha a mais (nas duas faces: dois ferros extras, a mesma bitola) junto à dobra do U
        xs.append(B - x0)
        if ctx.corrida is not ctx.arr.distribuicao:
            # corridas do bloco: o mesmo número, por igual de quina a quina (a barra da quina ficava colada à vizinha)
            xs = [x0 + k * (B - 2 * x0) / (len(xs) - 1) for k in range(len(xs))]
    yb, yt = cb + fi + fd_b / 2, hb - cb - fs - fd_b / 2
    nome = "Corrida do bloco" if ctx.corrida is not ctx.arr.distribuicao else "Distribuição da base"
    _linhas(ctx, "dist_base_inferior", f"{nome}, face inferior", "inferior", [(x, yb) for x in xs], L,
            ctx.cs, boa_aderencia(0.0, yb, hb), posicoes, ctx.corrida)
    _linhas(ctx, "dist_base_superior", f"{nome}, face superior", "superior", [(x, yt) for x in xs], L,
            ctx.cs, boa_aderencia(0.0, yt, hb), posicoes, ctx.corrida)
    m = ctx.m
    if m.dente and ctx.arr.dente is not None:
        hd, w, px = float(m.dente_altura), float(m.dente_largura), float(m.dente_posicao)
        fk = ctx.arr.dente.diametro / 1000.0
        yb0 = -hd + ctx.cs + fk + fd / 2
        if not ctx.compat:
            # D-386 item 1: a linha de baixo acima das dobras do fundo do estribo do dente
            D = pino_estribo(ctx.arr.dente.diametro, ctx.aco) or ctx.pino(ctx.arr.dente.diametro)
            yb0 = max(yb0, -hd + ctx.cs + fk / 2 + D / 2 + fk / 2 + FOLGA_CORDA)
        nd = int(math.floor((-ctx.cs - fd / 2 - yb0) / s + 1e-9)) + 1
        yd = [yb0 + k * s for k in range(max(nd, 0))]
        xl, xr = max(px + ctx.cs, ctx.cs + fi + fs), min(px + w - ctx.cs, B - ctx.cs - fi - fs)
        pts = [(xl + fk + fd / 2, y) for y in yd] + [(xr - fk - fd / 2, y) for y in yd]
        _linhas(ctx, "dist_dente", "Distribuição do dente (duas faces)", "dente", pts, L, ctx.cs, True, posicoes)


# ------------------------------------------------------------------------------------------------- bloco sobre estacas

FAIXA_FEIXE = 1.2          # NBR 6118:2023, 22.7.4.1.1: armadura do tirante concentrada em faixa ≈ 1,2 Ø da estaca
DMAX_FEIXE = DMAX_AGREGADO


def eixos_estacas(L: float, s: float) -> list[float]:
    """Eixos das estacas de uma linha ao longo de um trecho de pontas livres de comprimento L (m): n = máx(1, ⌈L/s⌉), a
    L/n uma da outra e a L/(2n) das pontas. O cálculo admite uma estaca a cada s em cada linha (binário por metro do
    MuroCalc): com ⌊L/s⌋ (até 24/12/2026) cada estaca de um trecho que não é múltiplo de s levava até o dobro da carga
    calculada; o espaçamento real nunca passa de s. Hipótese do primeiro corte (P.6c10): as duas linhas nas mesmas
    estações."""
    n = max(1, int(math.ceil(L / s - 1e-9)))
    return [(k + 0.5) * L / n for k in range(n)]


def _plano_feixe(ctx: _Ctx, L: float) -> dict | None:
    """Feixe em U sobre cada estaca, na face inferior do bloco (MuroCalc item 6.3b, D-57 do app; NBR 6118:2023,
    22.7.4.1.1): `feixe_estaca` barras do Ø da base inferior, centradas no eixo da estaca, com o passo Ø + a_h
    (18.3.2.2). As duas linhas nas mesmas estações dão um feixe só por estação (as famílias do app se fundem). O número de
    barras vem do arranjo (sem o cálculo do bloco, que fica para o porte do `bloco_estacas`)."""
    e = ctx.estacas
    n = ctx.arr.feixe_estaca
    if e is None or not n:
        return None
    phi = ctx.arr.base_inferior.diametro / 1000.0
    passo = phi + max(0.02, phi, 1.2 * DMAX_FEIXE)
    faixa = max(FAIXA_FEIXE * float(e.diametro), (n - 1) * passo + phi)
    est = eixos_estacas(L, float(e.espacamento))
    ts = [t + (k - (n - 1) / 2.0) * passo for t in est for k in range(n)]
    return dict(n=n, faixa=faixa, estacas=est, ts=ts)


def _estribo_bloco(ctx: _Ctx, L: float, posicoes: list) -> None:
    """Estribo fechado do bloco no cobrimento (MuroCalc item 6.3b e 8.60), só entre as faixas das estacas: de face a
    face da base, com o fecho de dois
    ganchos a 90° (ponta reta ≥ máx(10Ø; 7 cm), 9.4.6.1; pino da Tab. 9.2) trespassados de 2Ø no meio do maior console,
    longe do fuste."""
    bar = ctx.arr.estribo_bloco
    if ctx.estacas is None:
        return
    if bar is None:
        ctx.pend.append("Bloco sobre estacas sem o estribo fechado no arranjo (MuroCalc item 6.3b).")
        return
    phi, phi_mm, s = bar.diametro / 1000.0, bar.diametro, bar.espacamento
    D = pino_estribo(phi_mm, ctx.aco) or ctx.pino(phi_mm)
    rr = D / 2 + phi / 2
    leg = perna_gancho_estribo(phi_mm, "90")
    x0, x1 = ctx.cs + phi / 2, ctx.B - ctx.cs - phi / 2
    y0, y1 = ctx.cs + phi / 2, ctx.hb - ctx.cs - phi / 2
    talao = ctx.B - ctx.a - ctx.tb
    xc = (ctx.a + ctx.tb + ctx.B) / 2 if talao >= ctx.a else ctx.a / 2
    ov = 2 * phi
    xa, xb = xc + ov / 2, xc - ov / 2
    cantos = [(xa, y1 - leg), (xa, y1), (x0, y1), (x0, y0), (x1, y0), (x1, y1), (xb, y1), (xb, y1 - leg)]
    ts, av = estacoes(L, s, ctx.cs, phi_mm)
    ctx.avisos += [f"estribo do bloco: {x}" for x in av]
    feixe = _plano_feixe(ctx, L)
    if feixe:
        # só entre um conjunto de estacas e outro: fora das faixas dos feixes em U (arranjo do Eng. Rodrigo, 17/11/2026)
        ts = [t for t in ts if all(abs(t - te) > feixe["faixa"] / 2 for te in feixe["estacas"])]
    posicoes.append(ctx.pos("bloco_estribo", "Bloco sobre estacas, estribo fechado (de face a face da base)", "base",
                            phi_mm, s, cantos, [rr] * 6, ts,
                            ancoragem=dict(forma="estribo fechado", ponta_reta=leg, traspasse=ov, D=D,
                                           norma="NBR 6118:2023, 9.4.6.1 e Tab. 9.2; MuroCalc item 6.3b")))


# ------------------------------------------------------------------------------------------------- trecho e muro

def chave_barra(p: PosicaoMuro) -> tuple:
    """O que define a barra para o armador (item 8.69 do app, D-201): aço, Ø, forma, cotas, C; a face na base."""
    # o feixe sobre as estacas é a mesma barra do U de baixo: o mesmo N (a conferência acusa MESMA-FORMA, P.6c10)
    face = p.face if p.papel.startswith("base_") or p.papel == "bloco_feixe" else None
    return (face, p.aco, p.phi, p.forma, tuple(p.dimensoes_cm), p.comprimento_cm)


def validar_dados(d: MuroDados) -> list[str]:
    erros = [q.mensagem for q in mu.validar_muro(d.muro, "muro")]
    erros += [q.mensagem for q in mu.validar_arranjo(d.arranjo, d.muro if isinstance(d.muro, mu.Muro) else None)]
    if d.aco not in PINO_GANCHO:
        erros.append("aço deve ser CA-25, CA-50 ou CA-60")
    for nome, v in (("fck", d.fck), ("cobrimento do solo", d.cobrimento_solo),
                    ("cobrimento da face livre", d.cobrimento_livre)):
        if not (isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0):
            erros.append(f"{nome} deve ser número positivo")
    if not erros:
        m = d.muro
        if d.cobrimento_solo + d.cobrimento_livre >= min(m.espessura_topo, m.espessura_base) - 1e-9:
            erros.append("os cobrimentos das duas faces não cabem na espessura do fuste")
        if 2 * d.cobrimento_solo >= m.altura_base - 1e-9:
            erros.append("os cobrimentos não cabem na altura da base")
    return erros


def detalhar_trecho(d: MuroDados, L: float, nome: str = "T1") -> DetalheTrecho:
    """Posições de armadura de um trecho de pontas livres de comprimento L (m, pela linha de referência)."""
    erros = validar_dados(d)
    if erros:
        raise ValueError("; ".join(erros))
    if not L > 0:
        raise ValueError("comprimento do trecho deve ser positivo")
    ctx = _Ctx(d)
    posicoes: list[PosicaoMuro] = []
    _fuste(ctx, L, posicoes)
    _base_u(ctx, L, posicoes)
    _dente(ctx, L, posicoes)
    _distribuicao(ctx, L, posicoes)
    _estribo_bloco(ctx, L, posicoes)
    posicoes.sort(key=lambda p: ORDEM_PAPEIS.index(p.papel))
    vistos: dict = {}
    for p in posicoes:
        ch = chave_barra(p)
        if ch not in vistos:
            vistos[ch] = f"N{len(vistos) + 1}"
        p.N = vistos[ch]
        if p.comprimento > BARRA_COMERCIAL + _TOL:
            p.avisos.append(f"{p.N}: C = {p.comprimento_cm} cm passa da barra comercial de {BARRA_COMERCIAL:g} m; "
                            "emenda não detalhada")
    avisos = ctx.avisos + [a for p in posicoes for a in p.avisos]
    est = eixos_estacas(L, float(d.muro.estacas.espacamento)) if d.muro.estacas is not None else []
    if len(est) > 1 and est[1] - est[0] < 2.5 * float(d.muro.estacas.diametro) - _TOL:
        avisos.append(f"estacas a {_br(est[1] - est[0], 2)} m ao longo do trecho, menos de 2,5·Ø: aumentar o espaçamento "
                      "das estacas do muro")
    return DetalheTrecho(nome=nome, comprimento=L, posicoes=posicoes, avisos=avisos, pendencias=ctx.pend, estacas=est)


def detalhar_muro(d: MuroDados) -> list[DetalheTrecho]:
    """Um detalhe por trecho da linha de lançamento, cada um com as pontas livres (primeiro corte, D-158): os cantos em
    meia-esquadria do app ficam para depois, com o aviso no trecho."""
    trechos = mu._trechos(d.muro.pontos)
    saida = []
    for k, (a, b) in enumerate(trechos, start=1):
        det = detalhar_trecho(d, math.dist(a, b), f"{d.muro.nome}-T{k}" if len(trechos) > 1 else d.muro.nome)
        if len(trechos) > 1:
            det.avisos.append("trecho detalhado com as pontas livres: o canto com o trecho vizinho (meia-esquadria do "
                              "MuroCalc) não é detalhado neste corte (D-158)")
        saida.append(det)
    return saida


# ------------------------------------------------------------------------------------------------- gravação (P.6c4)

CAMPOS_DADOS = ("fck", "cobrimento_solo", "cobrimento_livre", "aco", "gama_c", "gama_s", "cota_topo")


def para_dict(d: MuroDados) -> dict:
    """Dados do detalhamento para gravar no documento de desenho (`aplicacao["dados"]`): o muro inteiro, o arranjo do
    dimensionamento (D-270), os materiais e os cobrimentos. Recusa o que `validar_dados` recusa."""
    erros = validar_dados(d)
    if erros:
        raise ValueError("; ".join(erros))
    from dataclasses import asdict
    return {"muro": asdict(d.muro), "arranjo": asdict(d.arranjo), **{c: getattr(d, c) for c in CAMPOS_DADOS},
            **({"compativel_murocalc": True} if d.compativel_murocalc else {})}   # gravado só quando ligado (D-386)


def _construtor(caminho_base: str):
    def construir(cls, dados, caminho):
        if not isinstance(dados, dict):
            raise ValueError(f"{caminho}: esperado objeto")
        desconhecidos = set(dados) - set(cls.__dataclass_fields__)
        if desconhecidos:
            raise ValueError(f"{caminho}: campos desconhecidos {sorted(desconhecidos)}")
        return cls(**dados)
    return construir


def de_dict(dados: dict) -> MuroDados:
    """Lê `para_dict` com leitura estrita (campo desconhecido é erro) e valida. Documento anterior à D-270 (o arranjo
    gravado dentro do muro): o arranjo de dentro do muro passa a ser o do detalhamento."""
    if not isinstance(dados, dict):
        raise ValueError("dados do muro: esperado objeto")
    desconhecidos = set(dados) - set(CAMPOS_DADOS) - {"muro", "arranjo", "compativel_murocalc"}
    if desconhecidos:
        raise ValueError(f"dados do muro: campos desconhecidos {sorted(desconhecidos)}")
    try:
        bruto_arr = dados["arranjo"] if "arranjo" in dados else dados["muro"]["arranjo"]
        arranjo = mu.construir_arranjo(bruto_arr, _construtor("arranjo"))
        muro = mu.construir_muro(dados["muro"], _construtor("muro"))
        d = MuroDados(muro=muro, arranjo=arranjo, **{c: dados[c] for c in CAMPOS_DADOS if c in dados},
                      compativel_murocalc=dados.get("compativel_murocalc", False) is True)
    except (KeyError, TypeError) as erro:
        raise ValueError(f"dados do muro: muro ou materiais inválidos ({erro})") from erro
    erros = validar_dados(d)
    if erros:
        raise ValueError("; ".join(erros))
    return d
