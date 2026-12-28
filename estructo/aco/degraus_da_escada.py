"""AS.11c: a resistência dos degraus de chapa dobrada e de madeira e das cantoneiras de apoio (D-4343 a D-4345). Sem Qt.

O aço segue a NBR 8800:2024 e a madeira, a NBR 7190-1:2022. Entradas em mm e kN, momentos em kN·m, salvo nota."""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.aco import barras as ba
from estructo.aco import ligacoes as lg
from estructo.aco.barras import Passo
from estructo.aco.ligacoes import Conferencia
from estructo.aco.ligacoes_escada import cordao, eletrodo
from estructo.aco.materiais import GAMA_A1, E, Aco
from estructo.modelo.conjuntos_metalicos import UMIDADES
from estructo.modelo.pecas_soldadas import MADEIRAS


# ------------------------------------------------------------------------------------------------ chapa dobrada
def degrau_dobrado(largura: float, t: float, frente: float, espelho: float, aco: Aco) -> tuple[float, float, list[Passo]]:
    """(I em m⁴, W em m³) equivalentes da chapa dobrada em Z, em m, com o momento em torno da horizontal. A seção não é simétrica: a tensão é
    σ = M·(Iy·z − Ixy·y)/(Ix·Iy − Ixy²) (Hibbeler, Resistência dos Materiais, flexão assimétrica), e a flecha vertical, a de Ix − Ixy²/Iy. A frente e o espelho, que o momento comprime
    num sentido ou no outro, contam com a largura efetiva de aba livre (NBR 8800:2024, 5.3.4.2), sem contar com a solda dele no degrau de cima; o piso, com a de parede apoiada nas duas bordas."""
    raiz = math.sqrt(E / aco.fy)
    livre, baixo = largura - 2 * t, t + ba.Elemento("frente", frente - t, t, 1, 0.45 * raiz, *ba._AL).largura_efetiva(1.0, aco.fy)  # noqa: SLF001
    piso = ba.Elemento("piso", livre, t, 1, 1.49 * raiz, *ba._AA).largura_efetiva(1.0, aco.fy)  # noqa: SLF001
    alto = ba.Elemento("espelho", espelho, t, 1, 0.45 * raiz, *ba._AL).largura_efetiva(1.0, aco.fy)  # noqa: SLF001
    # (y do centro, z do centro, largura, altura), y para trás e z para cima a partir da face de cima da frente; o piso sem o meio que não trabalha
    meio = (piso + 2 * t) / 2
    partes = [(meio / 2, -t / 2, meio, t), (largura - meio / 2, -t / 2, meio, t), (t / 2, -(t + baixo) / 2, t, baixo - t), (largura - t / 2, alto / 2, t, alto)]
    area = sum(b * h for _y, _z, b, h in partes)
    yc, zc = (sum(p[k] * p[2] * p[3] for p in partes) / area for k in (0, 1))
    ix = sum(b * h ** 3 / 12 + b * h * (z - zc) ** 2 for _y, z, b, h in partes)
    iy = sum(h * b ** 3 / 12 + b * h * (y - yc) ** 2 for y, _z, b, h in partes)
    ixy = sum(b * h * (y - yc) * (z - zc) for y, z, b, h in partes)
    det = ix * iy - ixy ** 2
    cantos = [(y + i * b / 2, z + j * h / 2) for y, z, b, h in partes for i in (-1, 1) for j in (-1, 1)]
    w = det / max(abs(iy * (z - zc) - ixy * (y - yc)) for y, z in cantos)
    i = det / iy
    return i, w, [Passo("bef do piso", 1000 * piso, "mm", "5.3.4.2"), Passo("bef do espelho", 1000 * alto, "mm", "5.3.4.2"), Passo("Ix", ix * 1e8, "cm⁴"), Passo("Iy", iy * 1e8, "cm⁴"),
                  Passo("Ixy", ixy * 1e8, "cm⁴"), Passo("W equivalente", w * 1e6, "cm³")]


def bandeja(largura: float, t: float, concreto: float, aco: Aco) -> tuple[float, float, list[Passo]]:
    """(I em m⁴, W em m³) da bandeja, um U com as abas para cima, sem contar com o concreto, em m. A carga comprime as abas, que entram com a largura efetiva de aba livre
    (NBR 8800:2024, 5.3.4.2), e a força no corrimão pode comprimir o piso, com a de parede apoiada nas duas bordas: vale o menor W; o I da flecha é o da carga."""
    raiz, livre = math.sqrt(E / aco.fy), largura - 2 * t
    aba = t + ba.Elemento("aba", concreto, t, 1, 0.45 * raiz, *ba._AL).largura_efetiva(1.0, aco.fy)  # noqa: SLF001
    efetivo = ba.Elemento("piso", livre, t, 1, 1.49 * raiz, *ba._AA).largura_efetiva(1.0, aco.fy)  # noqa: SLF001

    def secao(b: float, h: float) -> tuple[float, float]:
        piso, abas = b * t, 2 * t * (h - t)
        y = (piso * t / 2 + abas * (t + h) / 2) / (piso + abas)                   # da face de baixo
        i = b * t ** 3 / 12 + piso * (y - t / 2) ** 2 + 2 * t * (h - t) ** 3 / 12 + abas * ((t + h) / 2 - y) ** 2
        return i, i / max(y, h - y)
    (i, com_a_carga), (_i, ao_contrario) = secao(largura, aba), secao(efetivo + 2 * t, t + concreto)
    w = min(com_a_carga, ao_contrario)
    return i, w, [Passo("aba efetiva", 1000 * aba, "mm", "5.3.4.2"), Passo("bef do piso", 1000 * efetivo, "mm", "5.3.4.2"), Passo("I", i * 1e8, "cm⁴"), Passo("W", w * 1e6, "cm³")]


# ------------------------------------------------------------------------------------------------ madeira
# fc0,k e fv0,k em MPa e Ec0,med em MPa das folhosas (NBR 7190-1:2022, classes de resistência de florestas nativas)
CLASSES = {"D20": (20.0, 4.0, 10000.0), "D30": (30.0, 5.0, 12000.0), "D40": (40.0, 6.0, 14500.0), "D50": (50.0, 7.0, 16500.0), "D60": (60.0, 8.0, 19500.0)}
KMOD1 = {"permanente": 0.60, "longa": 0.70}                  # madeira serrada
KMOD2 = dict(zip(UMIDADES, (1.00, 0.90, 0.80, 0.70)))
FLUENCIA = dict(zip(UMIDADES, (0.8, 0.8, 2.0, 2.0)))         # φ, ações permanentes e de longa duração
GAMA_WC, GAMA_WV = 1.40, 1.80
NORMAL = 0.25                                                # fc90,k/fc0,k, da edição de 1997 (D-4345)
E_SOBRE_G = 16.0                                             # Gmed = E0,med/16
PSI2 = 0.4                                                   # NBR 8681, Tabela 6: locais com concentração de pessoas
FINAL = 300.0                                                # vão/300: a flecha final, com a fluência
ARRUELA = 3.0                                                # diâmetro da arruela do parafuso, em vezes o dele


@dataclass(frozen=True)
class Madeira:
    classe: str
    umidade: str

    def _fd(self, fk: float, gama: float, duracao: str = "longa") -> float:
        return KMOD1[duracao] * KMOD2[self.umidade] * fk / gama

    def fmd(self, duracao: str = "longa") -> float:
        """MPa: a flexão com a resistência à compressão paralela, a menor."""
        return self._fd(CLASSES[self.classe][0], GAMA_WC, duracao)

    @property
    def fvd(self) -> float:
        return self._fd(CLASSES[self.classe][1], GAMA_WV)

    @property
    def fc90d(self) -> float:
        return NORMAL * self.fmd()

    @property
    def e(self) -> float:
        return CLASSES[self.classe][2]

    @property
    def e_ef(self) -> float:
        """MPa: o módulo efetivo, kmod · Ec0,med (NBR 7190-1:2022), na rigidez que segura as longarinas."""
        return KMOD1["longa"] * KMOD2[self.umidade] * self.e


def w_equivalente(m: Madeira, largura: float, t: float, aco: Aco) -> float:
    """m³: o módulo de uma seção de aço com o momento resistente da prancha, em mm."""
    return largura * t ** 2 / 6 * 1e-9 * m.fmd() / (aco.fy / GAMA_A1)


def inercia_da_prancha(largura: float, t: float) -> float:
    """m⁴, em m."""
    return largura * t ** 3 / 12


def prancha(m: Madeira, largura: float, t: float, vao: float, aba: float, proprio: float, fixa: float, q: float, p: float, gamas: dict, balanco: bool = False) -> list[Conferencia]:
    """Um degrau de prancha maciça em mm, com o vão em mm, `proprio`, `fixa` e `q` em kN/m e a força concentrada `p`, em kN, no meio do vão. A força fica na borda da
    frente: a prancha se torce, presa ao giro nas pontas pelas cantoneiras, e a flexão dela conta com metade da largura (D-4345). `balanco`: a força vem da ponta e chega
    inteira ao apoio."""
    b = largura / 2 if p else largura
    vm = vao / 1000
    fixo = gamas["gama_peso_proprio"] * proprio + gamas["gama_permanente"] * fixa
    md = gamas["gama_variavel"] * (q * vm ** 2 / 8 + p * vm / 4)
    w, w_toda = b * t ** 2 / 6, largura * t ** 2 / 6
    # a permanente, na largura toda; sozinha, com o kmod dela
    sigma = 1e6 * (fixo * vm ** 2 / 8 / w_toda + md / w)
    so_ela = 1e6 * gamas["gama_permanente"] * (proprio + fixa) * vm ** 2 / 8 / w_toda
    fmd = m.fmd()
    comuns = (Passo("kmod", KMOD1["longa"] * KMOD2[m.umidade], "", "NBR 7190-1, 5.8.4"), Passo("largura", largura, "mm"), Passo("t", t, "mm"))
    saida = [max((Conferencia("Flexão da prancha", "NBR 7190-1, 6.3", s, f, "MPa", passos=(*comuns, Passo("largura que leva a força", b, "mm"), Passo("fc0,k", CLASSES[m.classe][0], "MPa"),
                                                                                  Passo("γw", GAMA_WC))) for s, f in ((sigma, fmd), (so_ela, m.fmd("permanente")))), key=lambda c: c.aproveitamento)]
    # a força a 2t do apoio: mais perto, ela desce direto na cantoneira; o apoio leva dela a mesma parte da cortante e da torção; τ = T/(α·b·t²) (Timoshenko)
    v = fixo * vm / 2 + gamas["gama_variavel"] * (q * vm / 2 + p)
    na_ponta_ = gamas["gama_variavel"] * p * (1.0 if balanco else 1 - 2 * t / vao)
    cortante = 1500 * (v - gamas["gama_variavel"] * p + na_ponta_) / (largura * t)
    torcao = 1000 * na_ponta_ * largura / 2 / (alfa_da_torcao(largura / t) * largura * t ** 2)
    saida.append(Conferencia("Cisalhamento da prancha", "NBR 7190-1, 6.4", cortante + torcao, m.fvd, "MPa", passos=(*comuns, Passo("τ da força cortante", cortante, "MPa"), Passo("τ da torção", torcao, "MPa"),
                                                                                                    Passo("fv0,k", CLASSES[m.classe][1], "MPa"), Passo("γw", GAMA_WV))))
    saida.append(Conferencia("Apoio da prancha na cantoneira", "NBR 7190-1, 6.2", 1000 * v / (b * aba), m.fc90d, "MPa", passos=(Passo("V", v, "kN"), Passo("largura", b, "mm"), Passo("aba", aba, "mm"),
                                                                                                                         Passo("fc90,k/fc0,k", NORMAL))))
    # flechas em mm; kN/m = N/mm
    ei = m.e * largura * t ** 3 / 12
    da_fixa, do_uso = 5 * (proprio + fixa) * vao ** 4 / 384 / ei, 5 * q * vao ** 4 / 384 / ei + 1000 * p * vao ** 3 / 48 / ei
    if p:                                                    # θ = (P·b/2)/2·(L/2)/(G·J), com J = β·b·t³
        do_uso += 1000 * p * (largura / 2) ** 2 * vao / 4 / (m.e / E_SOBRE_G * beta_da_torcao(largura / t) * largura * t ** 3)
    phi, limite = FLUENCIA[m.umidade], gamas["flecha_viga"]
    passos = (Passo("E0,med", m.e, "MPa"), Passo("da permanente", da_fixa, "mm"), Passo("da sobrecarga", do_uso, "mm"))
    saida.append(Conferencia("Flecha instantânea da prancha", "NBR 7190-1, Tabela 21", da_fixa + do_uso, vao / limite, "mm", passos=passos))
    saida.append(Conferencia("Flecha final da prancha", "NBR 7190-1, Tabela 21", da_fixa * (1 + phi) + do_uso * (1 + PSI2 * phi), vao / FINAL, "mm", passos=(*passos, Passo("φ", phi), Passo("ψ2", PSI2, "", "NBR 8681"))))
    return saida


# Timoshenko e Goodier, Teoria da Elasticidade, art. 109: τmax = T/(α·b·t²) e J = β·b·t³ do retângulo b × t
_TORCAO = ((1.0, 0.208, 0.1406), (1.5, 0.231, 0.196), (2.0, 0.246, 0.229), (2.5, 0.258, 0.249), (3.0, 0.267, 0.263), (4.0, 0.282, 0.281), (5.0, 0.291, 0.291), (10.0, 0.312, 0.312))


def _da_torcao(razao: float, k: int) -> float:
    razao = max(razao, 1 / razao)
    for a, b in zip(_TORCAO, _TORCAO[1:]):
        if razao <= b[0]:
            return a[k] + (b[k] - a[k]) * (razao - a[0]) / (b[0] - a[0])
    return _TORCAO[-1][k]


def alfa_da_torcao(razao: float) -> float:
    return _da_torcao(razao, 1)


def beta_da_torcao(razao: float) -> float:
    return _da_torcao(razao, 2)


# ------------------------------------------------------------------------------------------------ cantoneiras
def no_piso_de_chapa(t: float, d: float, aco: Aco) -> float:
    """kN que o piso, puxado pela cabeça de um parafuso, aguenta: a menor entre a charneira em leque, 2π·mp, e o puncionamento 0,6·π·dm·t·fu/γa2 (EN 1993-1-8, Tabela 3.4)."""
    return min(2 * math.pi * t ** 2 / 4 * aco.fy / GAMA_A1, 0.6 * math.pi * 1.5 * d * t * aco.fu / lg.GAMA_A2) / 1000


def no_piso_de_madeira(m: Madeira, d: float, furo: float) -> float:
    """kN: a arruela na madeira, com três vezes a resistência normal às fibras, que a madeira em volta ajuda (EN 1995-1-1, 8.5.2)."""
    return 3 * math.pi / 4 * ((ARRUELA * d) ** 2 - furo ** 2) * m.fc90d / 1000


def pino(classe: str, umidade: str, t: float, d: float, fu: float, ate_a_ponta: float) -> float:
    """kN de cálculo de um parafuso entre a cantoneira e a prancha, ao longo das fibras, com a cantoneira como chapa fina e sem o efeito de corda: EN 1995-1-1, (8.9),
    com fh,k de (8.32) e My,Rk de (8.30); e o rasgo da madeira até a ponta, em dois planos. ρk de 0,85 vez a densidade da classe (D-4345)."""
    m = Madeira(classe, umidade)
    fh, my = 0.082 * (1 - 0.01 * d) * 0.85 * MADEIRAS[classe], 0.3 * fu * d ** 2.6
    johansen = min(0.4 * fh * t * d, 1.15 * math.sqrt(2 * my * fh * d)) * KMOD1["longa"] * KMOD2[umidade] / GAMA_WC
    return min(johansen, 2 * ate_a_ponta * t * m.fvd) / 1000


def da_cantoneira(d, m: float, de_lado: float, aco: Aco, tw: float, fy_alma: float, fv: float, reacao: float, local: tuple[float, float] = (0.0, 0.0),
                  axial: float = 0.0) -> list[Conferencia]:
    """As duas abas e os parafusos de uma ponta do degrau (D-4343). `m` e `de_lado`: kN·m em torno do eixo da longarina e da vertical, como em
    `contencao_degraus.da_ligacao`; `fv`: kN no parafuso mais carregado `reacao` e `axial`, ao longo do degrau: na ponta toda. A reação entra na linha dos furos do piso e chega à alma pelos parafusos dela: o
    momento dessa distância e metade de `m` são de cada parafuso, que faz binário com a quina ou com a ponta da aba, a mais perto dele."""
    fy, saida = aco.fy / GAMA_A1 / 1000, []
    da_quina, braco = d.gabarito, min(d.gabarito, d.aba - d.gabarito)
    furo = d.parafuso + 1.6
    passos = (Passo("M", m, "kN·m"), Passo("M de lado", de_lado, "kN·m"), Passo("força no parafuso, na alma", fv, "kN"), Passo("força ao longo do degrau", axial, "kN"), Passo("da quina ao furo", da_quina, "mm"), Passo("braço", braco, "mm"))
    m, de_lado = 1000 * m, 1000 * de_lado
    fragil, de_lado_fragil = m + 1000 * local[0], de_lado + 1000 * local[1]

    def puxa(m_, lado_):
        return (m_ / 2 + fv * da_quina) / braco + lado_ / d.entre + axial / 2
    c = lg.combinados(puxa(fragil, de_lado_fragil), fv, d.parafuso, lg.classe("ASTM A325"))
    saida.append(Conferencia("Parafuso do degrau", c.item, c.sd, c.rd, "", passos=(*passos, *c.passos)))
    largura = d.faixa - furo
    ao_meio = da_quina - d.lateral / 2                       # até o meio da outra aba (AISC Steel Construction Manual, 14ª ed., parte 9, b nas cantoneiras)
    momento = m / 2 + (fv + de_lado / d.entre + axial / 2) * ao_meio
    saida.append(Conferencia("Flexão da cantoneira", "5.4.2", momento / 1000, largura * d.lateral ** 2 / 4 * fy / 1000, "kN·m", passos=(
        *passos, Passo("do furo ao meio da outra aba", ao_meio, "mm"), Passo("largura sem o furo", largura, "mm"), Passo("t", d.lateral, "mm"), Passo("fy", aco.fy, "MPa"))))
    if d.grade:                                              # as portantes, soldadas dos dois lados na aba
        from estructo.aco.contencao_degraus import portantes
        n, _alto, tb = portantes(d)
        q = 1000 * (3 * fragil / (n * d.aba ** 2) + 3 * de_lado_fragil / (n * d.aba * d.largura))
        perna = min(d.perna, max(tb, lg.perna_minima(tb))) or lg.perna_minima(min(tb, d.lateral))
        saida.append(cordao("Solda do degrau", math.hypot(q, 1000 * 4 * reacao / (2 * n * d.aba)), perna, eletrodo("E70XX"), *passos))
    else:
        nome, rd = d.no_piso
        ft, corre = fragil / 2 / braco, de_lado_fragil / d.entre + axial / 2
        c = lg.combinados(ft, corre, d.parafuso, lg.classe(nome))
        saida.append(Conferencia("Parafuso do piso na cantoneira", c.item, c.sd, c.rd, "", passos=(*passos, *c.passos)))
        saida.append(Conferencia(*(("Arruela na madeira", "EN 1995-1-1, 8.5.2") if d.fmd else ("Piso puxado pelo parafuso", "5.4.2")), ft, rd, passos=passos))
        if d.fmd:
            liquida = d.largura - 2 * furo
            saida.append(Conferencia("Flexão da prancha na ligação", "NBR 7190-1, 6.3", 1000 * m / (liquida * d.piso ** 2 / 6), d.fmd, "MPa", passos=(
                *passos, Passo("largura sem os furos", liquida, "mm"), Passo("t", d.piso, "mm"))))
        else:
            saida.append(Conferencia("Flexão do piso na ligação", "5.4.2", m / 1000, d.largura * d.piso ** 2 / 4 * fy / 1000, "kN·m", passos=(Passo("largura", d.largura, "mm"), Passo("t", d.piso, "mm"))))
    f = puxa(m, de_lado)
    saida.append(Conferencia("Flexão da alma da longarina", "5.4.2", f, 2 * math.pi * tw ** 2 / 4 * fy_alma / GAMA_A1 / 1000, passos=(Passo("força no parafuso", f, "kN"), Passo("tw", tw, "mm"))))
    return saida


def na_ponta(d, forca: float, resto: float, furos: list[float], antes: float, web: tuple[float, float], fy_alma: float, aco: Aco) -> list[Conferencia]:
    """Uma ponta do degrau com as cargas verticais, como `ligacoes_escada.do_degrau`. `furos`: da borda da frente aos parafusos da alma; `web`: (espessura, fu) da alma."""
    s, meio = abs(furos[1] - furos[0]), sum(furos) / 2
    fv = forca * (0.5 + meio / s) + resto / 2
    saida, furo = da_cantoneira(d, 0.0, 0.0, aco, web[0], fy_alma, fv, forca + resto), d.parafuso + 1.6
    for t, fu, lf in ((d.lateral, aco.fu, d.aba - d.gabarito - furo / 2), (*web, 2 * d.parafuso)):
        c = lg.contato(fv, lf, d.parafuso, t, fu)
        saida.append(Conferencia("Pressão no furo do degrau", c.item, c.sd, c.rd, passos=c.passos))
    if d.grade:                                              # a chapa da frente leva a força pela altura da aba, com um filete só
        saida.append(cordao("Solda do degrau", 1000 * (forca * (1 + antes / d.largura) + resto / 2) / d.aba, lg.perna_minima(min(d.t, d.lateral)), eletrodo("E70XX"),
                            Passo("V", forca + resto, "kN"), Passo("lw", d.aba, "mm")))
    return saida
