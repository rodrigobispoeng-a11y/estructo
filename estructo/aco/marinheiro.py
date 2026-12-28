"""AS.10: a escada marinheiro, num modelo de barras só dela (D-3711 a D-3713). Sem Qt.

Os montantes, os degraus, os braços da fixação, as travessas e a gaiola formam um pórtico espacial elástico preso nas fixações; o pé apoiado no
piso não conta, a favor delas. Os casos são o peso próprio, uma pessoa em cada degrau, a mão no alto dos montantes e, na gaiola, as duas
cargas de ensaio da NF EN 14122-4. Os tubos seguem a NBR 8800; as barras chatas e o U da travessa, as tensões elásticas.

Sinais: x para quem sobe, y para a direita dele, z para cima. Forças em kN, comprimentos do modelo em m, ligações em mm.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import ligacoes as lg
from estructo.aco import ligacoes_escada as le
from estructo.aco import no_de_tubos as nt
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.ligacoes import Conferencia
from estructo.aco.materiais import E, G, GAMA_A1, GAMA_A2, PESO_ESPECIFICO, Aco
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import SecaoAco, secao
from estructo.analitico.solver import nucleo as nu
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import macros_marinheiro as mm

TIPO = "Escada marinheiro"
CORPO, MAOS = 0.30, 1.20                 # m: do degrau ao centro do corpo, e dos pés às mãos (D-3711)
MAOS_NO_MINIMO = 0.60                    # m: mais baixas que isto as mãos não puxam mais do que nesta altura
PERTO_DO_MONTANTE = 0.10                 # m, do montante ao pé, na posição que mais o carrega
PAREDE_NO_DEGRAU, PAREDE_NO_BRACO = "Parede do montante no degrau", "Parede do montante no braço"
PAREDES_NO_ARCO = ("Flexão da parede do montante no arco", "Flexão da parede do montante no arco, os dois filetes juntos", "Largura eficaz do arco na parede do montante no arco",
                   "Punção na parede do montante no arco", "Escoamento das paredes de lado do montante no arco", "Enrugamento das paredes de lado do montante no arco",
                   "Esmagamento das paredes de lado do montante no arco", "Corte da parede do montante no arco")
NO_ARCO, NA_VERTICAL = 1.0, 0.5          # kN: para baixo num ponto do arco; para fora numa barra vertical (ensaios da NF EN 14122-4)
MONTANTE, DEGRAU, BRACO, TRAVESSA, ARCO, VERTICAL, RIGIDA = "montante", "degrau", "braço", "travessa", "arco", "vertical", "rígida"


@dataclass
class _Chata:
    """Barra chata: `h` na direção de referência, `t` na outra, em m."""
    h: float
    t: float

    @property
    def area(self) -> float:
        return self.h * self.t

    ix = property(lambda s: s.t * s.h ** 3 / 12)
    iy = property(lambda s: s.h * s.t ** 3 / 12)
    j = property(lambda s: max(s.h, s.t) * min(s.h, s.t) ** 3 / 3)

    def resiste(self, fy: float) -> tuple[float, float, float, float, float]:
        """(N, Mx, My, T, V) plásticos de cálculo, kN e kN·m; T do retângulo: 0,6·fy·t²·(h − t/3)/2 (monte de areia)."""
        f, (g, p) = 1000 * fy / GAMA_A1, (max(self.h, self.t), min(self.h, self.t))
        return f * self.area, f * self.t * self.h ** 2 / 4, f * self.h * self.t ** 2 / 4, 0.6 * f * p * p * (g - p / 3) / 2, 0.6 * f * self.area


@dataclass
class Modelo:
    nos: list = field(default_factory=list)
    elementos: list = field(default_factory=list)
    tipos: list = field(default_factory=list)
    onde: dict = field(default_factory=dict)
    presos: dict = field(default_factory=dict)               # nó → (índice da fixação, lado)
    giram: set = field(default_factory=set)                  # dos presos, os que um parafuso só segura: livres em volta dele
    de_lado: set = field(default_factory=set)                # os que só não andam na horizontal
    rotulas: set = field(default_factory=set)                # os que giram em todas as direções
    peso: dict = field(default_factory=dict)                 # nó → kN

    def no(self, x: float, y: float, z: float) -> int:
        chave = (round(x, 5), round(y, 5), round(z, 5))
        if chave not in self.onde:
            self.onde[chave] = len(self.nos)
            self.nos.append(chave)
        return self.onde[chave]

    def barra(self, tipo: str, a: int, b: int, s, ref) -> None:
        if a == b:
            return
        self.elementos.append(nu.Elemento(a, b, 1000 * E, 1000 * G, s.area, s.ix, s.iy, s.j, ref))
        self.tipos.append(tipo)
        metade = 0.0 if tipo == RIGIDA else s.area * PESO_ESPECIFICO * math.dist(self.nos[a], self.nos[b]) / 2
        for n in (a, b):
            self.peso[n] = self.peso.get(n, 0.0) + metade

    def linha(self, tipo: str, pontos, s, ref) -> None:
        nos = [self.no(*p) for p in pontos]
        for a, b in zip(nos, nos[1:]):
            self.barra(tipo, a, b, s, ref)


def montar(s: mm.Marinheiro, v: dict) -> tuple[Modelo, dict]:
    """O modelo e as seções por tipo."""
    poste, degrau, braco = (secao(v[k]) for k in ("montante", "degrau", "braco"))
    secoes = {MONTANTE: poste, DEGRAU: degrau, BRACO: braco, ARCO: _Chata(v["h_arco"] / 1000, v["t_arco"] / 1000),
              VERTICAL: _Chata(v["l_vertical"] / 1000, v["t_vertical"] / 1000), TRAVESSA: secao(v["travessa"])}
    m, para_ca, para_cima = Modelo(), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)
    pe = v["t_placa"] / 1000 if v["pe"] == cj.CHUMBADO else v["folga_pe"]
    zs = sorted({round(z, 5) for z in (pe, s.topo, *(k * s.e for k in range(1, s.degraus + 1)), *(f.z for f in s.fixacoes), *s.arcos)})
    for y in (s.y, -s.y):
        m.linha(MONTANTE, [(s.x, y, z) for z in zs], poste, para_ca)
    for k in range(1, s.degraus + 1):
        m.linha(DEGRAU, [(s.x, y, k * s.e) for y in (s.y, v["largura"] / 2 - PERTO_DO_MONTANTE, 0.0, -s.y)], degrau, para_cima)
    for k, f in enumerate(s.fixacoes):
        x = f.face
        if f.travessa:
            x += secoes[TRAVESSA].b / 2
            presos = {_na_travessa(s, f, braco, lado): lado for lado in (1, -1)}
            m.linha(TRAVESSA, [(x, y, f.z) for y in sorted({s.y, -s.y, *presos}, reverse=True)], secoes[TRAVESSA], para_cima)
            m.presos.update({m.no(x, y, f.z): (k, lado) for y, lado in presos.items()})
            if f.parafusos:
                m.giram.update(m.no(x, y, f.z) for y in presos)
        for lado in (1, -1):
            m.linha(BRACO, [(x, lado * s.y, f.z), (s.x, lado * s.y, f.z)], braco, para_cima)
            if not f.travessa:
                m.presos[m.no(x, lado * s.y, f.z)] = (k, lado)
    if s.arcos:
        _gaiola(m, s, secoes, braco)
    return m, secoes


def _gaiola(m: Modelo, s: mm.Marinheiro, secoes: dict, dura) -> None:
    linha = [(s.x, s.linha[0][1]), *s.linha[1:-1], (s.x, s.linha[-1][1])]
    pontos = [linha[0]]                                      # a do arco partida onde as verticais passam
    for a, b in zip(linha, linha[1:]):
        d = math.dist(a, b)
        dentro = sorted((t, (x, y)) for x, y, _ang in s.barras
                        if 1e-6 < (t := ((x - a[0]) * (b[0] - a[0]) + (y - a[1]) * (b[1] - a[1])) / d) < d - 1e-6
                        and abs((x - a[0]) * (b[1] - a[1]) - (y - a[1]) * (b[0] - a[0])) / d < 1e-6)
        pontos += [*(p for _t, p in dentro), b]
    for z in s.arcos:
        m.linha(ARCO, [(*p, z) for p in pontos], secoes[ARCO], (0.0, 0.0, 1.0))
        for lado in (1.0, -1.0):                             # do eixo do montante à face em que o arco se solda
            m.linha(RIGIDA, [(s.x, lado * s.y, z), (s.x, lado * s.linha[0][1], z)], dura, (0.0, 0.0, 1.0))
    alturas = sorted({*s.arcos, *((a + b) / 2 for a, b in zip(s.arcos, s.arcos[1:]))})
    for x, y, ang in s.barras:
        # `h` da barra chata segue o arco: a referência é a tangente
        m.linha(VERTICAL, [(x, y, z) for z in alturas], secoes[VERTICAL], (-math.sin(ang), math.cos(ang), 0.0))


# --- os casos -------------------------------------------------------------------------------------------------------
def casos(s: mm.Marinheiro, v: dict, m: Modelo) -> list[tuple[str, float | None, dict[int, tuple]]]:
    """(nome, γ ou nada: o da ação variável, {nó: (Fx, Fy, Fz, 0, 0, 0)}), sem o peso próprio. As cargas de ensaio da gaiola já são o valor que ela
    aguenta com deformação permanente de até 10 mm: entram com 1,0 e a seção plastificada (D-3713)."""
    P, saida = v["pessoa"], []
    for k in range(1, s.degraus + 1):
        z, maos = k * s.e, k * s.e + MAOS
        if maos <= s.H + 1e-6:
            alto = min(range(k + 1, s.degraus + 1), key=lambda i: abs(i * s.e - maos)) * s.e
            seguram = [0.0]
        else:
            alto = min((n[2] for n in m.nos if n[:2] == (round(s.x, 5), round(s.y, 5))), key=lambda c: abs(c - maos))
            seguram = [s.y, -s.y]
        # as mãos puxam e os pés empurram: P · 0,30 = H · altura das mãos; o que falta onde não há em que segurar entra como momento no degrau
        H = P * CORPO / max(alto - z, MAOS_NO_MINIMO)
        M = P * CORPO - H * max(alto - z, 0.0)
        segura = {m.no(s.x, y, alto): H / len(seguram) for y in seguram} if alto > z + 1e-6 else {}
        for nome, y in ((f"Pessoa no degrau {k}", 0.0), (f"Pessoa no degrau {k}, junto do montante", v["largura"] / 2 - PERTO_DO_MONTANTE)):
            cargas = {m.no(s.x, y, z): (-H if segura else 0.0, 0.0, -P, 0.0, M, 0.0)}
            cargas.update({n: (h, 0.0, 0.0, 0.0, 0.0, 0.0) for n, h in segura.items()})
            saida.append((nome, None, cargas))
    if s.topo > s.H + 0.05:
        n, H = m.no(s.x, s.y, s.topo), P * CORPO / MAOS
        saida += [(f"Mão no alto do montante, {onde}", None, {n: (*f, 0.0, 0.0, 0.0, 0.0)}) for onde, f in (
            ("para trás", (H, 0.0)), ("para fora", (0.0, H)), ("para dentro", (0.0, -H)))]
    if s.arcos:
        fundo = max(s.barras, key=lambda b: b[0])
        lado = max(s.barras, key=lambda b: b[1])
        saida += [(f"1 kN no arco {k}, {onde}", 1.0, {m.no(x, y, z): (0.0, 0.0, -NO_ARCO, 0.0, 0.0, 0.0)})
                  for k, z in enumerate(s.arcos, 1) for onde, (x, y, _ang) in (("no fundo", fundo), ("no lado", lado))]
        for k, (a, b) in enumerate(zip(s.arcos, s.arcos[1:]), 1):
            for x, y, ang in (fundo, lado):
                saida.append((f"0,5 kN numa vertical, entre os arcos {k} e {k + 1}", 1.0,
                              {m.no(x, y, (a + b) / 2): (NA_VERTICAL * math.cos(ang), NA_VERTICAL * math.sin(ang), 0.0, 0.0, 0.0, 0.0)}))
    return saida


def resolver(m: Modelo, cargas: list[dict[int, tuple]]) -> tuple[np.ndarray, dict[int, np.ndarray]]:
    """De cada caso, só com cargas nos nós: (caso × elemento × 12 forças nas pontas, eixos locais; {nó preso: caso × 6, o que o apoio faz na
    escada, nos eixos do modelo})."""
    presos = {n: (True, True, *(False,) * 4) if n in m.de_lado else (True,) * 3 + (False,) * 3 if n in m.rotulas else
              (True, True, True, n not in m.giram, True, True) for n in m.presos}
    u = np.array(nu.deslocamentos_varios([nu.Problema(m.nos, m.elementos, presos, q) for q in cargas])).reshape(len(cargas), -1, 6)
    k, giro = [], []
    for el in m.elementos:
        a, b = m.nos[el.i], m.nos[el.j]
        k.append(nu.rigidez_local(el, math.dist(a, b)))
        giro.append(nu.eixos(a, b, el.v_ref))
    i, j, R = (np.array(x) for x in ([el.i for el in m.elementos], [el.j for el in m.elementos], giro))
    pontas = np.stack([u[:, i, :3], u[:, i, 3:], u[:, j, :3], u[:, j, 3:]], axis=2)              # caso × elemento × 4 × 3
    f = np.einsum("eab,ceb->cea", np.array(k), np.einsum("exy,cepy->cepx", R, pontas).reshape(len(cargas), len(i), 12))
    globais = np.einsum("exy,cepx->cepy", R, f.reshape(len(cargas), len(i), 4, 3)).reshape(len(cargas), len(i), 2, 6)
    reacoes = {n: globais[:, i == n, 0].sum(axis=1) + globais[:, j == n, 1].sum(axis=1) - np.array([q.get(n, (0.0,) * 6) for q in cargas]) for n in presos}
    return f, reacoes


# --- resistências -----------------------------------------------------------------------------------------------------
def torcao_do_tubo(s: SecaoAco, aco: Aco) -> float:
    """kN·m, da parede fina fechada (Bredt): 2·A0·t·0,60·fy/γa1."""
    dentro = math.pi * (s.h - s.tw) ** 2 / 4 if s.forma == "TC" else (s.h - s.tw) * (s.b - s.tw)
    return 2 * dentro * s.tw * 0.60 * aco.fy * 1000 / GAMA_A1


def do_tubo(nome: str, f: np.ndarray, s: SecaoAco, aco: Aco, kl: float, lb: float) -> list[Conferencia]:
    """A pior ponta de `f`: linhas (N, Vy, Vz, T, My, Mz) nos eixos da barra, z na altura da seção. A torção entra inteira na soma."""
    nt, nc = ba.tracao(s, aco).rd, ba.compressao(s, aco, kl, kl).rd
    mx, my, t = ba.flexao_x(s, aco, lb).rd, ba.flexao_y(s, aco).rd, torcao_do_tubo(s, aco)
    vy, vx = ba.cortante_y(s, aco).rd, ba.cortante_x(s, aco).rd
    soma = [ba.interacao(q[0], min(nt, nc), q[4], mx, q[5], my) + abs(q[3]) / t for q in f]
    q = f[int(np.argmax(soma))]
    corte = np.abs(f[:, 2]) / vy + np.abs(f[:, 1]) / vx
    c = f[int(np.argmax(corte))]
    return [Conferencia(f"Flexão com força axial {nome}", "5.5.1.2", float(max(soma)), 1.0, "", passos=(
                ba.Passo("N", abs(q[0]), "kN"), ba.Passo("Mx", abs(q[4]), "kN·m"), ba.Passo("My", abs(q[5]), "kN·m"), ba.Passo("T", abs(q[3]), "kN·m"),
                ba.Passo("NRd", min(nt, nc), "kN"), ba.Passo("MRd,x", mx, "kN·m"), ba.Passo("MRd,y", my, "kN·m"), ba.Passo("TRd", t, "kN·m"))),
            Conferencia(f"Cortante {nome}", "5.4.3", float(max(corte)), 1.0, "", passos=(
                ba.Passo("Vy", abs(c[2]), "kN"), ba.Passo("Vx", abs(c[1]), "kN"), ba.Passo("VRd,y", vy, "kN"), ba.Passo("VRd,x", vx, "kN")))]


def da_chata(nome: str, f: np.ndarray, s: _Chata, aco: Aco) -> Conferencia:
    """Barra chata plastificada: (N/NRd + Mx/MRd,x + My/MRd,y)² + (T/TRd + V/VRd)² ≤ 1, somas a favor da segurança (5.5.2.3)."""
    nr, mx, my, tr, vr = s.resiste(aco.fy)
    normal = np.abs(f[:, 0]) / nr + np.abs(f[:, 4]) / mx + np.abs(f[:, 5]) / my
    corte = np.abs(f[:, 3]) / tr + np.hypot(f[:, 1], f[:, 2]) / vr
    soma = np.hypot(normal, corte)
    k = int(np.argmax(soma))
    return Conferencia(f"Flexão com torção {nome}", "5.5.2.3", float(soma[k]), 1.0, "", passos=(
        ba.Passo("Mx", abs(f[k, 4]), "kN·m"), ba.Passo("My", abs(f[k, 5]), "kN·m"), ba.Passo("T", abs(f[k, 3]), "kN·m"), ba.Passo("MRd,x", mx, "kN·m"),
        ba.Passo("MRd,y", my, "kN·m"), ba.Passo("TRd", tr, "kN·m")))


def por_tensoes(nome: str, f: np.ndarray, s, wt: float, aco: Aco) -> Conferencia:
    """Seções sem regra pronta: √(σ² + 3·τ²) elástico contra fy/γa1, com as máximas no mesmo ponto (5.5.2.3, a favor da segurança)."""
    sigma = np.abs(f[:, 0]) / s.area + np.abs(f[:, 4]) / s.wx + np.abs(f[:, 5]) / s.wy
    tau = np.abs(f[:, 3]) / wt + 1.5 * np.hypot(f[:, 1], f[:, 2]) / s.area
    total = np.sqrt(sigma ** 2 + 3 * tau ** 2) / 1000
    k = int(np.argmax(total))
    return Conferencia(f"Tensão {nome}", "5.5.2.3", float(total[k]), aco.fy / GAMA_A1, "MPa", passos=(
        ba.Passo("N", abs(f[k, 0]), "kN"), ba.Passo("Mx", abs(f[k, 4]), "kN·m"), ba.Passo("My", abs(f[k, 5]), "kN·m"), ba.Passo("T", abs(f[k, 3]), "kN·m"),
        ba.Passo("σ", sigma[k] / 1000, "MPa"), ba.Passo("τ", tau[k] / 1000, "MPa")))


def _wt_aberto(p: SecaoAco) -> float:
    return (p.h + 2 * p.b) * p.tw ** 2 / 3


def solda_do_tubo(titulo: str, q, s: SecaoAco, perna: float, fw: float, conta: float = math.inf) -> Conferencia:
    """Filete no contorno de um tubo retangular com (N, Vy, Vz, T, My, Mz) na ponta. `conta`: mm de cada filete de cima e de baixo que valem, metade em cada quina
    (`no_de_tubos.largura_da_solda`)."""
    b, h = 1000 * s.b, 1000 * s.h
    n, vy, vz, t, my, mz = (abs(float(x)) for x in q)
    ef = min(b, conta)
    comp, wx, wy = 2 * (ef + h), ef * h + h * h / 3, b * h + (b ** 3 - (b - ef) ** 3) / (3 * b)
    tensao = 1000 * n / comp + 1e6 * my / wx + 1e6 * mz / wy
    corte = 1000 * vz / (2 * h) + 1000 * vy / (2 * ef) + 1e6 * t / (2 * ef * h)
    return le.cordao(titulo, math.hypot(tensao, corte), perna, fw, ba.Passo("N", n, "kN"), ba.Passo("V", math.hypot(vy, vz), "kN"), ba.Passo("M", math.hypot(my, mz), "kN·m"),
                     ba.Passo("comprimento", comp, "mm"))


def _plana(lado: float, t: float) -> float:
    """mm: a parte plana da face de um tubo dobrado, com raio de fora de 2t em cada canto."""
    return 1000 * (lado - 4 * t)


def solda_no_montante(titulo: str, q, s: SecaoAco, plana: float, perna: float, fw: float, conta: float = math.inf) -> Conferencia:
    """Um tubo retangular na face do montante. Se ele passa da parte plana dela, só os filetes de cima e de baixo contam, no comprimento dela. `conta` como em `solda_do_tubo`."""
    if 1000 * s.b + 2 * perna <= plana:
        return solda_do_tubo(titulo, q, s, perna, fw, conta)
    L, h = min(1000 * s.b, plana), 1000 * s.h
    ef = min(L, conta)
    n, vy, vz, t, my, mz = (abs(float(x)) for x in q)
    de_lado = (L ** 3 - (L - ef) ** 3) / (3 * L)             # mm²: dos dois filetes, com o que vale nas pontas deles
    por_mm = math.hypot(1000 * n / (2 * ef) + 1e6 * my / (h * ef) + 1e6 * mz / de_lado, 1000 * math.hypot(vy, vz) / (2 * ef) + 1e6 * t / (h * ef))
    return le.cordao(titulo, por_mm, perna, fw, ba.Passo("N", n, "kN"), ba.Passo("V", math.hypot(vy, vz), "kN"), ba.Passo("My", my, "kN·m"),
                     ba.Passo("Mz", mz, "kN·m"), ba.Passo("comprimento", 2 * ef, "mm"))


def no_no_montante(s: SecaoAco, aco: Aco, poste: SecaoAco, do_poste: Aco, de_frente: bool, n: float = 0.0) -> nt.NoT:
    """O tubo `s` que chega em esquadro na face da frente (`de_frente`) ou de lado do montante. `n`: tensão no montante sobre fy."""
    face, fundo = (poste.b, poste.h) if de_frente else (poste.h, poste.b)
    return nt.NoT(1000 * face, 1000 * fundo, 1000 * poste.tw, do_poste.fy, 1000 * s.b, 1000 * s.h, 1000 * s.tw, aco.fy, s.forma == "TC", n)


def parede_do_montante(titulo: str, f: np.ndarray, no: nt.NoT) -> Conferencia:
    """N, momento na vertical e de lado somados em linha (6.3.2.1.3), com o momento na face. Linhas de `f` como em `do_tubo`."""
    nr, mi, mo = (max(x, 1e-9) for x in nt.resistencias(no))
    soma = np.abs(f[:, 0]) / nr + np.abs(f[:, 4]) / mi + np.abs(f[:, 5]) / mo
    k = int(np.argmax(soma))
    return Conferencia(titulo, nt.ITEM, float(soma[k]), 1.0, "", passos=(
        ba.Passo("N", abs(f[k, 0]), "kN"), ba.Passo("M na vertical", abs(f[k, 4]), "kN·m"), ba.Passo("M de lado", abs(f[k, 5]), "kN·m"), ba.Passo("β", no.beta, ""),
        ba.Passo("kn", no.kn, ""), ba.Passo("NRd", nr, "kN"), ba.Passo("MRd na vertical", mi, "kN·m"), ba.Passo("MRd de lado", mo, "kN·m")))


def so_reprova(perfis: list, tubo: str, motivos: dict[str, str], falta) -> list:
    """`motivos`: {nome da conta da parede: por que a norma não a cobre}. Essas contas reprovam a escada e nunca dizem que ela atende: a que passa sai do resultado e vira
    aviso, com o número. `perfis`: `PerfilVerificado` da escada."""
    fora = [v for p in perfis for v in p.verificacoes if v.nome in motivos and v.aproveitamento <= 1.0]
    for motivo in dict.fromkeys(motivos[v.nome] for v in fora):
        pior = max((v for v in fora if motivos[v.nome] == motivo), key=lambda v: v.aproveitamento)
        resto = ", fora a conta que já reprova" if any(motivos.get(v.nome) == motivo and v not in fora for p in perfis for v in p.verificacoes) else ""
        falta(f"parede do {tubo} nas soldas{resto}: a conta dá até {100 * pior.aproveitamento:.0f} % ({pior.nome.lower()}), mas {motivo}")
    return [replace(p, verificacoes=tuple(v for v in p.verificacoes if v not in fora)) for p in perfis]


# --- fixações ---------------------------------------------------------------------------------------------------------
def na_parede(r, v: dict, braco, a: float, larg: float, alt: float, bloco, aco: Aco) -> list[Conferencia]:
    """Dois parabolts, um a `a` mm acima e o outro abaixo do braço. `r`: (x para fora da parede, y, z, momentos) que a escada faz na placa."""
    from estructo.aco import base_pilar as bp
    from estructo.aco.pe_topo_escada import CHUMBADORES, _base, _do_grupo
    fx, fy, fz, mx, my, mz = (float(q) for q in r)
    d, t = CHUMBADORES[v["diametro"]], v["t_placa"]
    base, nomes = _base([(a, 0.0), (-a, 0.0)], (alt, larg), t, bloco, v["fck"], 0.0, d, 1000.0)
    # o momento do peso puxa um deles contra a face oposta do braço; o de lado, os dois contra a face lateral dele
    comum = max(fx, 0.0) / 2 + 1000 * abs(mz) / (500 * braco.b) / 2
    um = 1000 * abs(my) / (a + 500 * braco.h)
    dy = 1000 * abs(mx) / (2 * a)
    lado = math.copysign(1.0, fy) if fy else 1.0
    cortes = {"C1": (fz / 2, fy / 2 + lado * dy), "C2": (fz / 2, fy / 2 - lado * dy)}
    e = bp.EsforcoBase(um, (0.0, 0.0), 0.0, 0.0, np.zeros(0), {"C1": (comum + um, math.hypot(*cortes["C1"])), "C2": (comum, math.hypot(*cortes["C2"]))},
                       math.hypot(fy, fz), cortes)
    b = a - 500 * braco.h
    return [*_do_grupo("Chumbadores da fixação", base, e), le.placa_rigida("Flexão da placa da fixação", t, b, min(3.5 * b, larg), d, comum + um, aco.fu)]


def no_perfil(r, v: dict, braco, a: float, alt: float, do_perfil: tuple[float, float], aco: Aco) -> list[Conferencia]:
    """Dois parafusos na mesma altura, a `a` mm de cada lado do braço; `do_perfil`: (espessura, fu) da parede atrás da placa."""
    from estructo.aco.fabricacao import PARAFUSOS
    fx, fy, fz, mx, my, mz = (abs(float(q)) for q in r)
    d, furo, _p = PARAFUSOS[v["diametro"]]
    ft = fx / 2 + 1000 * mz / (a + 500 * braco.b) + 1000 * my / (alt / 2) / 2
    fv = math.hypot(fy / 2, fz / 2 + 1000 * mx / (2 * a))
    return _parafusos("da fixação", ft, fv, d, furo, ((v["t_placa"], aco.fu), do_perfil), [
        le.placa_rigida("Flexão da placa da fixação", v["t_placa"], a - 500 * braco.b, min(3.5 * (a - 500 * braco.b), alt), d, ft, aco.fu)])


def _parafusos(onde: str, ft: float, fv: float, d: float, furo: float, paredes, mais) -> list[Conferencia]:
    c = lg.combinados(ft, fv, d, lg.classe("ASTM A325"))
    saida = [Conferencia(f"Parafusos {onde}", c.item, c.sd, c.rd, "", passos=(ba.Passo("tração", ft, "kN"), ba.Passo("corte", fv, "kN"), *c.passos)), *mais]
    for t, fu in paredes:
        c = lg.contato(fv, max(25.0, 1.75 * d) - furo / 2, d, t, fu)
        saida.append(Conferencia(f"Pressão no furo {onde}", c.item, c.sd, c.rd, passos=c.passos))
    return saida


# --- no edifício -------------------------------------------------------------------------------------------------------
class SemConta(Exception):
    """Por que a escada não tem resistência nem forças nos apoios."""


@dataclass
class Resolvida:
    """A escada de uma macro com as forças de todos os casos: primeiro com as fixações firmes e, nos perfis, de novo com elas girando (D-3811)."""
    s: mm.Marinheiro
    v: dict
    m: Modelo
    secoes: dict
    nomes: list[str]
    esforcos: np.ndarray                                     # como em `resolver`
    reacoes: dict[int, np.ndarray]
    apoios: dict[int, object]                                # fixação → o prisma do perfil que a segura
    com_giro: bool
    em_servico: dict[int, np.ndarray] = field(default_factory=dict)              # as reações sem os γ (AS.10g)

    def na_travessa(self, k: int, lado: int) -> float:
        """m do eixo do pilar ao ponto em que a travessa se prende, daquele lado."""
        f = self.s.fixacoes[k]
        return _na_travessa(self.s, f, self.secoes[BRACO], lado) - f.eixo

    def tracao_da_travessa(self, F, M) -> float:
        """kN num parafuso dela, com a ação da escada no nó: o binário entre ele e a borda do U, e a força vertical na meia largura do U."""
        trav = self.secoes[TRAVESSA]
        return abs(float(F[0])) + 1000 * (abs(float(M[1])) + abs(float(F[2])) * trav.b / 2 + abs(float(M[2]))) / (500 * trav.h)


def _na_travessa(s: mm.Marinheiro, f: mm.Fixacao, braco: SecaoAco, lado: int) -> float:
    """y em que a travessa se prende: no parafuso, no meio da mesa que fica de topo para ela ou, na face soldada, a 50 mm do eixo do pilar. A menos de meia largura do
    braço, os dois contam no mesmo ponto: o toco entre eles não trabalha como barra. Se os dois lados caírem no mesmo braço, ficam onde estão."""
    c = f.parafusos / 1000 or (sum(f.mesas) / 2 if f.mesas else mm.NA_FACE)
    deste, outro = (next((q for q in (s.y, -s.y) if abs(y - q) <= braco.b / 2), y) for y in (f.eixo + lado * c, f.eixo - lado * c))
    return deste if deste != outro else f.eixo + lado * c


def resolvida(edificio, c, gamas: dict) -> Resolvida:
    """A macro `c` resolvida; `SemConta` quando ela não serve mais no edifício."""
    from estructo.aco.apoio_marinheiro import prisma_da_fixacao
    from estructo.geometria.pecas_de_aco import prismas
    v = cj.conferir(cj.MARINHEIRO, c.parametros)
    try:
        s = mm.resolver(c, v, edificio)
        feitas = mm.escada_marinheiro(c, v, edificio)
    except cj.ConjuntoInvalido:                              # o perfil que a segurava saiu do lugar
        raise SemConta("resistência; aplique a macro de novo") from None
    if not _como_na_macro(c, feitas, {x.id: x for x in (*edificio.barras_metalicas, *edificio.chapas_metalicas)}) or not _parafusos_da_macro(edificio, c, feitas):
        raise SemConta("resistência, porque as peças não estão como a macro as faz; aplique a macro de novo")
    m, secoes = montar(s, v)
    peso = {n: (0.0, 0.0, -gamas["gama_peso_proprio"] * q, 0.0, 0.0, 0.0) for n, q in m.peso.items()}
    nomes, cargas, usados = [], [], []
    for nome, gama, forcas in casos(s, v, m):
        total = dict(peso)
        usados.append(gamas["gama_variavel"] if gama is None else gama)
        for n, q in forcas.items():
            total[n] = tuple((gamas["gama_variavel"] if gama is None else gama) * a + b for a, b in zip(q, total.get(n, (0.0,) * 6)))
        nomes.append(nome)
        cargas.append(total)
    cargas.append(peso)                                      # sozinho, para tirar os γ
    esforcos, reacoes = resolver(m, cargas)
    so_peso = {n: r[-1:] for n, r in reacoes.items()}
    esforcos, reacoes = esforcos[:-1], {n: r[:-1] for n, r in reacoes.items()}
    com_giro = v["fixacao"] != cj.NA_PAREDE and len(s.fixacoes) > 1
    if com_giro:                                             # a parede fina do perfil cede com o momento, e a força fica (D-3811)
        m.rotulas = set(m.presos)
        outros, dos_apoios = resolver(m, cargas)
        m.rotulas = set()
        so_peso = {n: np.repeat([r[0], dos_apoios[n][-1]], len(cargas) - 1, axis=0) for n, r in so_peso.items()}
        usados, outros, dos_apoios = usados * 2, outros[:-1], {n: r[:-1] for n, r in dos_apoios.items()}
        nomes += [f"{n}, fixações girando" for n in nomes]
        esforcos, reacoes = np.concatenate([esforcos, outros]), {n: np.concatenate([r, dos_apoios[n]]) for n, r in reacoes.items()}
    ids = {f.id for f in s.fixacoes if f.id}
    pecas = prismas(edificio, ids) if ids else []
    apoios = {k: q for k, f in enumerate(s.fixacoes) if f.id and (q := prisma_da_fixacao(s, f, pecas)) is not None}
    em_servico = {n: so_peso[n] / gamas["gama_peso_proprio"] + (r - so_peso[n]) / np.array(usados)[:, None] for n, r in reacoes.items()}
    return Resolvida(s, v, m, secoes, nomes, esforcos, reacoes, apoios, com_giro, em_servico)


def verificar(edificio, c, aco_do_perfil, gamas: dict, faltas: dict, portico=None) -> list:
    """`PerfilVerificado` do montante, dos degraus, da gaiola, das fixações e do perfil junto delas, da macro `c`. `faltas` como em `aco.escadas`; `portico`: o
    `Verificador`, que soma as forças da escada nas vigas e nos pilares que a seguram (AS.10c)."""
    from estructo.aco.escadas import _conferidas, _piores, _solda
    from estructo.aco.verificacao_edificio import PerfilVerificado

    def falta(texto):
        faltas.setdefault((TIPO, texto), []).append(c.nome)
    try:
        x = (portico.marinheiros.resolvidas.get(c.id) if portico is not None else None) or resolvida(edificio, c, gamas)
    except SemConta as erro:
        falta(str(erro))
        return []
    s, v, m, secoes, esforcos, reacoes = x.s, x.v, x.m, x.secoes, x.esforcos, x.reacoes
    por_id = {q.id: q for q in (*edificio.barras_metalicas, *edificio.chapas_metalicas)}
    tipos = np.array(m.tipos)
    aco = {k: aco_do_perfil(v[k]) for k in ("montante", "degrau", "braco", "travessa")}
    chapa = buscar_aco(v["aco"])
    zs = [f.z for f in s.fixacoes]
    solto = max([b - a for a, b in zip(zs, zs[1:])] + [2.1 * (s.topo - zs[-1]), zs[0]])
    das_fixacoes = _dados_das_fixacoes(edificio, c, x, aco_do_perfil, falta)
    nos_apoios = _nos_apoios(edificio, c, x, aco_do_perfil, falta, portico)
    por: dict[str, list[Verificacao]] = {}
    do_apoio: dict[int, list[Verificacao]] = {}
    fw = le.eletrodo("E70XX")
    braco = secoes[BRACO]
    poste = secoes[MONTANTE]
    perna = lg.perna_minima(1000 * min(braco.tw, poste.tw))
    # a perna e o eletrodo do modelo, do lado mais fraco: a escada lançada antes da MET.29r tem a perna mínima
    no_modelo = {q.id: q for q in edificio.soldas_metalicas}
    soldas = {k: min(((_solda(edificio, no_modelo, c.criadas.get(f"{chave}{letra}")) or (lg.perna_minima(1000 * min(secoes[k].tw, poste.tw)), fw)) for letra, _y in mm.LADOS),
                     key=lambda q: q[0] * q[1]) for k, chave in ((DEGRAU, "SD"), (BRACO, "SM"))}
    chegadas = {k: no_no_montante(secoes[k], aco[a], poste, aco["montante"], k == BRACO) for k, a in ((DEGRAU, "degrau"), (BRACO, "braco"))}
    contam = {k: nt.largura_da_solda(chegadas[k], le.cordao("", 0.0, *q).rd) for k, q in soldas.items()}
    if s.arcos:
        plana_do_arco = _plana(poste.h, poste.tw)
        no_arco = nt.NoT(1000 * poste.h, 1000 * poste.b, 1000 * poste.tw, aco["montante"].fy, plana_do_arco, v["t_arco"], v["t_arco"], chapa.fy)
        solda_do_arco = min(((_solda(edificio, no_modelo, c.criadas.get(f"SG{letra}")) or (lg.perna_minima(min(v["t_arco"], no_arco.t0)), fw)) for letra, _y in mm.LADOS),
                            key=lambda q: q[0] * q[1])
        conta_no_arco = nt.largura_da_solda(no_arco, le.cordao("", 0.0, *solda_do_arco).rd, True)
        ate_a_ponta = [1000 * min(z, s.topo - z) for t, el in zip(m.tipos, m.elementos) if t == RIGIDA for z in [m.nos[el.i][2]]]

        def paredes_no_arco(f, n):
            """Em cada nó e em cada conta, o pior."""
            todas = [parede_no_arco(q, poste, aco["montante"], chapa, v, ponta, n) for q, ponta in zip(f[:, 6:], ate_a_ponta)]
            return [max(iguais, key=lambda q: q.aproveitamento) for iguais in zip(*todas)]
    # as pontas dos degraus e dos braços que chegam nos montantes
    chegam = {k: np.array([[t == k and m.nos[n][0] == round(s.x, 5) and abs(m.nos[n][1]) == round(s.y, 5) for n in (el.i, el.j)] for t, el in zip(m.tipos, m.elementos)])
              for k in (DEGRAU, BRACO)}
    for caso, nome in enumerate(x.nomes):
        f = esforcos[caso]
        pontas = {k: f[tipos == k].reshape(-1, 6) for k in set(m.tipos)}

        def somar(chave, lista, nome=nome):
            por.setdefault(chave, []).extend(_conferidas(lista, nome))
        somar(MONTANTE, do_tubo("do montante", pontas[MONTANTE], secoes[MONTANTE], aco["montante"], solto, solto))
        somar(DEGRAU, [*do_tubo("do degrau", pontas[DEGRAU], secoes[DEGRAU], aco["degrau"], v["largura"], v["largura"]),
                       _solda_do_degrau(pontas[DEGRAU], secoes[DEGRAU], poste, *soldas[DEGRAU], contam[DEGRAU])])
        somar(BRACO, do_tubo("do braço", pontas[BRACO], braco, aco["braco"], 2 * s.x, s.x))
        nos_postes = {k: f.reshape(-1, 2, 6)[q] for k, q in chegam.items()}
        tensao = float(np.max(np.abs(pontas[MONTANTE][:, 0]) / poste.area + np.abs(pontas[MONTANTE][:, 4]) / poste.wx + np.abs(pontas[MONTANTE][:, 5]) / poste.wy)) / 1000
        nos_ = {k: replace(no, n=tensao / no.fy0) for k, no in chegadas.items()}
        somar(DEGRAU, [parede_do_montante(PAREDE_NO_DEGRAU, nos_postes[DEGRAU], nos_[DEGRAU])])
        somar(BRACO, [max((solda_do_tubo("Solda do braço", q, braco, perna, fw) for q in f.reshape(-1, 2, 6)[~chegam[BRACO] & (tipos == BRACO)[:, None]]), key=lambda x: x.aproveitamento),
                      max((solda_no_montante("Solda do braço no montante", q, braco, _plana(poste.b, poste.tw), *soldas[BRACO], contam[BRACO]) for q in nos_postes[BRACO]),
                          key=lambda x: x.aproveitamento),
                      parede_do_montante(PAREDE_NO_BRACO, nos_postes[BRACO], nos_[BRACO])])
        if TRAVESSA in pontas:
            somar(BRACO, [por_tensoes("na travessa", pontas[TRAVESSA], secoes[TRAVESSA], _wt_aberto(secoes[TRAVESSA]), aco["travessa"])])
        if s.arcos:
            somar(ARCO, [da_chata("do arco da gaiola", pontas[ARCO], secoes[ARCO], chapa),
                         da_chata("da vertical da gaiola", pontas[VERTICAL], secoes[VERTICAL], chapa),
                         _solda_do_arco(pontas[RIGIDA], v, plana_do_arco, conta_no_arco, *solda_do_arco),
                         *paredes_no_arco(f[tipos == RIGIDA], tensao / no_arco.fy0)])
        for n, (k, lado) in m.presos.items():
            somar(BRACO, das_fixacoes(k, lado, -reacoes[n][caso]))
        for k, conferir in nos_apoios.items():
            no_perfil_, na_solda = conferir({lado: (-reacoes[n][caso, :3], -reacoes[n][caso, 3:]) for n, (i, lado) in m.presos.items() if i == k})
            do_apoio.setdefault(k, []).extend(_conferidas(no_perfil_, nome))
            somar(BRACO, na_solda)
    saida, primeiro = [], {MONTANTE: "ME", DEGRAU: "DG1", BRACO: "BE1"}
    for chave, comp in ((MONTANTE, s.topo), (DEGRAU, v["largura"]), (BRACO, s.x)):
        b = por_id[c.barras[primeiro[chave]]]
        saida.append(PerfilVerificado(b.id, f"{c.nome}-{'fixação' if chave == BRACO else chave}", TIPO, b.perfil, aco_do_perfil(b.perfil).nome, comp, (solto, solto) if chave == MONTANTE else (comp, comp),
                                      solto if chave == MONTANTE else comp, (), verificacoes=_piores(por[chave])))
    if s.arcos:
        arco = por_id[c.criadas["AR1"]]
        saida.append(PerfilVerificado(arco.id, f"{c.nome}-gaiola", TIPO, arco.descricao.partition(", L")[0], chapa.nome, 0.0, (0.0, 0.0), 0.0, (), verificacoes=_piores(por[ARCO])))
    pior: dict[tuple, tuple] = {}                            # de cada perfil, a fixação que mais o solicita
    for k, casos_ in do_apoio.items():
        if casos_:
            f, piores = s.fixacoes[k], _piores(casos_)
            chave = (f.id, x.apoios[k].nome)
            if chave not in pior or piores[0].aproveitamento > pior[chave][1][0].aproveitamento:
                pior[chave] = (k, piores)
    for (ident, perfil), (k, piores) in pior.items():
        q = x.apoios[k]
        saida.append(PerfilVerificado(ident, f"{c.nome}-apoio {_nome_do_apoio(edificio, ident)}", TIPO, perfil, aco_do_perfil(perfil).nome, q.s1 - q.s0, (0.0, 0.0), 0.0, (), verificacoes=piores))
    motivos = {nome: motivo for nome, k in ((PAREDE_NO_DEGRAU, DEGRAU), (PAREDE_NO_BRACO, BRACO)) if (motivo := nt.fora_dos_limites(chegadas[k]))}
    if s.arcos and (motivo := _montante_fora_da_chapa(poste, aco["montante"])):
        motivos |= dict.fromkeys(PAREDES_NO_ARCO, motivo)
    return so_reprova(saida, "montante", motivos, falta)


def _nome_do_apoio(edificio, ident: str) -> str:
    return next(q.nome for q in (*edificio.barras_metalicas, *edificio.pilares, *(w for p in edificio.pavimentos for w in p.vigas)) if q.id == ident)


def _nos_apoios(edificio, c, x: Resolvida, aco_do_perfil, falta, portico) -> dict:
    """{fixação: a função de `apoio_marinheiro.conferencias`}, com os avisos do que fica fora."""
    from estructo.aco import apoio_marinheiro as ap
    from estructo.aco.escadas import _solda
    if not x.apoios:
        return {}
    if not x.com_giro:
        falta("alma e da mesa do perfil sob o momento da escada, que só tem uma altura de fixação")
    do_portico = portico.marinheiros if portico is not None else None
    fora = sorted({_nome_do_apoio(edificio, x.s.fixacoes[k].id) for k in x.apoios
                   if do_portico is None or x.s.fixacoes[k].id not in do_portico.somados or secao(x.apoios[k].nome).forma == "L"})
    if fora:
        falta(f"flexão de {', '.join(fora)} com quem sobe na escada")
    if do_portico:
        if sem := do_portico.sem_movimento(portico.pecas, {x.s.fixacoes[k].id for k in x.apoios}):
            falta(f"movimento da face em que ela se prende em {', '.join(sem)}, barra emendada ou curva, ou pilar com mais de um perfil")
        if do_portico.sem_torcao:
            falta(f"torção que ela causa em {', '.join(sorted(do_portico.sem_torcao))}, de até " + f"{max(do_portico.sem_torcao.values()):.2f} kN·m".replace(".", ","))
        if do_portico.nas_pontas:
            nome, maior = max(do_portico.nas_pontas.items(), key=lambda q: q[1])
            falta("ligação rotulada ou sem conta das pontas dos perfis com a torção que ela leva até lá, de até " + f"{maior:.2f} kN·m".replace(".", ",") + f" ({nome})")
    soldas = {q.id: q for q in edificio.soldas_metalicas}
    return {k: ap.conferencias(x, k, aco_do_perfil, falta, _solda(edificio, soldas, c.criadas.get(f"ST{k + 1}")),
                                portico.tensao(x.s.fixacoes[k].id) if portico is not None else 1.0) for k in x.apoios}


def _como_na_macro(c, feitas, por_id) -> bool:
    for k, b in feitas.items():
        x = por_id.get(c.barras.get(k))
        if x is None or x.perfil != b.perfil or max(math.dist(x.inicio, b.inicio), math.dist(x.fim, b.fim)) > 1e-4:
            return False
    return all((x := por_id.get(c.criadas.get(k))) is not None and x.espessura == q.espessura and x.contorno == q.contorno and math.dist(x.origem, q.origem) < 1e-4
               for k, q in feitas.feito.chapas.items())


def _parafusos_da_macro(edificio, c, feitas) -> bool:
    achados = {g.id: g.lugares for g in edificio.parafusos_metalicos}
    return all(len(q := achados.get(c.criadas.get(k), ())) == len(g.lugares) and all(math.dist(a, b) < 1e-4 for a, b in zip(q, g.lugares))
               for k, g in feitas.feito.parafusos.items())


def _solda_do_degrau(f: np.ndarray, s: SecaoAco, poste: SecaoAco, perna: float, fw: float, conta: float) -> Conferencia:
    """`conta` como em `solda_do_tubo`; no degrau redondo o contorno perde o mesmo que o do quadrado de lado igual ao diâmetro."""
    if s.forma == "TR":
        return max((solda_no_montante("Solda do degrau", q, s, _plana(poste.h, poste.tw), perna, fw, conta) for q in f), key=lambda x: x.aproveitamento)
    d = 1000 * s.h
    ef = min(conta, d) / d
    comp, w = math.pi * d * (1 + ef) / 2, math.pi * d * d / 4 * min((3 * ef + 1) / 4, (4 - (1 - ef) ** 3) / 4)
    tensao = 1000 * np.abs(f[:, 0]) / comp + 1e6 * np.hypot(f[:, 4], f[:, 5]) / w
    corte = 2000 * np.hypot(f[:, 1], f[:, 2]) / comp + 1e6 * np.abs(f[:, 3]) / (2 * w)
    q = np.hypot(tensao, corte)
    k = int(np.argmax(q))
    return le.cordao("Solda do degrau", float(q[k]), perna, fw, ba.Passo("M", math.hypot(f[k, 4], f[k, 5]), "kN·m"), ba.Passo("V", math.hypot(f[k, 1], f[k, 2]), "kN"),
                     ba.Passo("comprimento", comp, "mm"))


def _montante_fora_da_chapa(poste: SecaoAco, aco: Aco) -> str:
    """O limite da NBR 16239 para chapa em tubo retangular (6.5.1.2) que o montante não atende sob o arco; vazio, atende."""
    from estructo.aco import parede_do_tubo as pt
    fora = [c for c in pt.disposicoes(pt.Parede(False, 1000 * poste.h, 1000 * poste.b, 1000 * poste.tw, aco.fy, aco.fu, 0.0, 1.0)) if c.aproveitamento > 1 + 1e-9]
    return f"o montante passa do limite de «{fora[0].titulo.lower()}» ({fora[0].item})" if fora else ""


def parede_no_arco(f, poste: SecaoAco, aco: Aco, chapa: Aco, v: dict, ponta: float, n: float) -> list[Conferencia]:
    """A face do montante sob o arco: os dois filetes deitados dele, como os da travessa no pilar (D-3814). `f`: (N, Vy, Vz, T, My, Mz) no meio da espessura do arco; `ponta`:
    mm do meio do arco à ponta do montante."""
    from estructo.aco.apoio_marinheiro import parede_do_tubo
    n1, vy, vz, t, my, mz = (abs(float(q)) for q in f)
    my, mz = my + vz * v["t_arco"] / 2000, mz + vy * v["t_arco"] / 2000                      # até a face do montante
    plana, t0 = _plana(poste.h, poste.tw), 1000 * poste.tw
    feitas = parede_do_tubo((n1, 0.0, 0.0), (0.0, my, mz), poste, aco, chapa, False, plana, v["t_arco"], v["h_arco"], ponta, n)
    # junto do filete a parede leva também o que corre na face, que as outras contas não têm
    fluxo = _solda_do_arco(np.array([(n1, vy, vz, t, my, mz)]), v, plana, plana, 1.0, 1.0).sd
    corte = Conferencia(PAREDES_NO_ARCO[-1], "6.5.5", fluxo, 0.6 * t0 * min(aco.fy / GAMA_A1, aco.fu / GAMA_A2), "N/mm", passos=(
        ba.Passo("T", t, "kN·m"), ba.Passo("t0", t0, "mm"), ba.Passo("fy", aco.fy, "MPa"), ba.Passo("fu", aco.fu, "MPa")))
    return [*(replace(q, titulo=q.titulo.replace("do pilar", "do montante no arco").replace("da travessa", "do arco"),
                    passos=tuple(replace(p, simbolo=p.simbolo.replace("da travessa", "do arco")) for p in q.passos)) for q in feitas), corte]


def _solda_do_arco(f: np.ndarray, v: dict, plana: float, conta: float, perna: float, fw: float) -> Conferencia:
    """Dois filetes deitados, em cima e embaixo do arco, na parte `plana` do montante (mm); de cada um vale `conta`, metade em cada ponta (NBR 16239, Tabela A.3)."""
    h, L = v["h_arco"], min(plana, conta)
    de_lado = (plana ** 3 - (plana - L) ** 3) / (3 * plana)
    n, vx, vz, my, mz, t = (np.abs(f[:, k]) for k in (0, 1, 2, 4, 5, 3))
    # em volta do eixo do montante a placa gira no plano da face: o binário dos dois filetes; os outros momentos puxam os filetes para fora
    q = np.hypot(1000 * (vx + vz) / (2 * L) + 1e6 * t / (h * L), 1000 * n / (2 * L) + 1e6 * my / (h * L) + 1e6 * mz / de_lado)
    k = int(np.argmax(q))
    return le.cordao("Solda do arco no montante", float(q[k]), perna, fw, ba.Passo("comprimento", 2 * L, "mm"), ba.Passo("T", t[k], "kN·m"))


def _dados_das_fixacoes(edificio, c, x: Resolvida, aco_do_perfil, falta):
    """Devolve a função (fixação, lado, ação na placa) → conferências, e avisa o que fica de fora."""
    from estructo.aco import apoio_marinheiro as ap
    from estructo.aco.escadas import _solda
    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.aco.pe_topo_escada import CHUMBADORES
    s, v, secoes = x.s, x.v, x.secoes
    braco, aco, d = secoes[BRACO], buscar_aco(v["aco"]), PARAFUSOS[v["diametro"]][0]
    borda = max(25.0, mm._acima(1.75 * d))  # noqa: SLF001
    larg = 2 * mm._acima(max(500 * braco.b + 20.0, 2.5 * d))  # noqa: SLF001
    na_vertical = mm._ate_o_parafuso(v, 1000 * braco.h)  # noqa: SLF001
    sem = False
    if v["fixacao"] == cj.NA_PAREDE:
        if v["parede"] == cj.ALVENARIA:
            falta("fixação na alvenaria: os chumbadores dependem do bloco e do produto")
            sem = True
        elif CHUMBADORES[v["diametro"]] is None:
            falta(f"fixação na parede; não há dado de catálogo para chumbadores de {v['diametro']}")
            sem = True
        falta("parede em que ela se prende, que recebe o peso dela e o de quem sobe")
    perfis = {k: (secao(q.nome), aco_do_perfil(q.nome).fu) for k, q in x.apoios.items()}
    if any(f.travessa for f in s.fixacoes):
        falta("flexão local da alma da travessa onde o braço se solda")
    soldas, do_braco = {q.id: q for q in edificio.soldas_metalicas}, {}
    for k, q in x.apoios.items():
        f = s.fixacoes[k]
        if f.travessa or f.parafusos:
            continue
        for letra, lado in mm.LADOS:
            solda, face = _solda(edificio, soldas, c.criadas.get(f"SB{letra}{k + 1}")), ap.face_do_braco(s, f, q)
            linhas = ap.filetes_do_braco(face, braco, solda[0]) if solda and face else None
            if linhas:
                do_braco[k, lado] = linhas, *solda
            else:
                falta(f"solda do braço no {q.nome}: " + ("nele não há face plana para ela" if solda else "ela não está no modelo"))
    trav = secoes[TRAVESSA]

    def conferir(k: int, lado: int, r) -> list[Conferencia]:
        f = s.fixacoes[k]
        if not f.id:
            if sem:
                return []
            ate_o_topo = min(1000 * (s.H - f.z), 1000.0)
            return na_parede(r, v, braco, na_vertical, larg, 2 * (na_vertical + borda), (2 * ate_o_topo, 2000.0, 1000 * v["t_parede"]), aco)
        p, fu = perfis.get(k, (None, 0.0))
        if not f.parafusos or p is None:
            q = do_braco.get((k, lado))                      # soldada; sem face para ela: `falta`, acima
            return [ap.grupo_de_filetes(ap.SOLDA_DO_BRACO, q[0], r[:3], r[3:], *q[1:])] if q else []
        if not f.travessa:
            return no_perfil(r, v, braco, f.parafusos, f.placa, (1000 * min(p.tw, p.tf), fu), aco)
        # sem giro no plano da face: ele já é binário vertical entre os dois parafusos
        ft = x.tracao_da_travessa(r[:3], r[3:])
        dd, furo, _p = PARAFUSOS[v["diametro"]]
        return _parafusos("da travessa", ft, math.hypot(r[1], r[2]), dd, furo, ((1000 * trav.tw, aco_do_perfil(v["travessa"]).fu), (1000 * p.tf, fu)), [])
    return conferir
