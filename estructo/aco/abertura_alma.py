"""Resistência do perfil I na seção da abertura da alma, sem reforço (MET.42e, D-4404). Sem Qt.

A NBR 8800:2024, Anexo F, manda considerar o efeito da abertura (F.1 e F.2) e remete, em F.5, ao AISC Design Guide 2 (Darwin, «Steel and Composite Beams with
Web Openings», 1990). As equações daqui são as do capítulo 3 dele para a viga de aço: a abertura tira momento plástico, e cada tê, em cima e embaixo dela, leva
o cortante com a flexão do quadro que a abertura forma (Vierendeel). A dispensa de F.3 não se usa: a conta sai sempre.

A redonda de diâmetro D vale D × D no momento e 0,45·D × 0,9·D no cortante (3.7b4). Medidas em m, forças em kN; `e` é a altura do centro, do meio do perfil.
"""
from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import barras as ba
from estructo.aco.materiais import E, Aco
from estructo.aco.secoes import SecaoAco, secao_t

FI = 0.90                        # DG2, 3.2: calibrado com os ensaios; dá um pouco menos que 1/γa1
KN = 1e3
FY_MAIOR = 450.0                 # MPa (65 ksi): até onde vão os ensaios
# O guia tem dois patamares de esbeltez da alma (3.7a2), que não se conseguiu conferir numa fonte legível (D-4404). Vale o limite da NBR 8800, 5.4.3.1.1 e 5.4.3.2 (kv = 5,0), até onde
# a alma escoa por cortante sem flambar, e, dentro dele, os tetos do patamar mais severo do guia
ALMA = 1.10 * math.sqrt(5.0)     # × √(E/fy)
COMPRIDA = 2.2                   # a0/h0
TETO = 0.45                      # de Vp
MESA = 0.38                      # × √(E/fy), 3.7a1: a compacta da NBR 8800
RAIO = 0.016                     # m (5/8"), ou duas almas, 3.7b2
TE_CURTO = 4.0                   # ν: até aqui o tê comprimido não precisa da conta de coluna (3.7a3)
DO_EIXO = 1.0                    # m: do eixo do pórtico ao do perfil, que pode estar alinhado por cima; a outra repetição do pavimento está mais longe
SERIE = 0.60                     # m: maior que a malha da laje e que o passo das nervuras, menor que a distância entre vigas
PEQUENA = 0.02                   # da força cortante resistente: a carga concentrada menor que isto não conta
MOMENTO, CORTANTE, JUNTOS, TE = ("Abertura na alma: momento", "Abertura na alma: cortante", "Abertura na alma: momento com cortante",
                                 "Abertura na alma: tê comprimido")

COMECO_DO_J = "Flambagem lateral com a abertura na alma"
NOTA_DO_J = f"{COMECO_DO_J}: a redução da constante de torção (J) segue o AISC Design Guide 2, 3.7a4, numa equação ainda não conferida no guia impresso. Confira esta peça."
NOTA_DA_FLECHA = "A flecha é a da viga sem as aberturas da alma, que a aumentam um pouco."


@dataclass(frozen=True)
class Abertura:
    nome: str
    x: float                     # do começo da peça ao centro
    comprimento: float           # a0
    altura: float                # h0
    e: float
    raio: float

    @property
    def redonda(self) -> bool:
        return abs(self.comprimento - self.altura) < 1e-6 and self.raio >= self.altura / 2 - 1e-6

    @property
    def do_cortante(self) -> tuple[float, float]:
        """(a0, h0) da retangular que vale por ela no cortante."""
        return (0.45 * self.altura, 0.9 * self.altura) if self.redonda else (self.comprimento, self.altura)

    @property
    def pontas(self) -> tuple[float, float]:
        return self.x - self.comprimento / 2, self.x + self.comprimento / 2


@dataclass(frozen=True)
class NaAbertura:
    """As resistências, já com o φ."""
    momento: float
    cortante: float
    tes: tuple[float, float]     # o cortante de cada tê, o de cima e o de baixo
    nus: tuple[float, float]     # a0/s deles
    passos: tuple[ba.Passo, ...]


def no_modelo(edificio) -> dict[str, list[tuple]]:
    """id do perfil → [(nome da ligação, A, B, v0, v1, raio)] das aberturas lançadas (MET.42d), em m."""
    saida: dict[str, list[tuple]] = {}
    for y in (*edificio.ligacoes_metalicas, *edificio.conjuntos_metalicos):
        for i, *resto in y.vazios:
            saida.setdefault(i, []).append((y.nome, *resto))
    return saida


def da_peca(lancadas: list[tuple], trechos: list[tuple]) -> list[Abertura]:
    """As que ficam na peça. `trechos`: (abscissa do começo, ponta, ponta) de cada barra dela no pórtico. A de outro vão ou de outra repetição do pavimento fica de fora."""
    saida = []
    for nome, a, b, v0, v1, raio in lancadas:
        meio, perto = (np.array(a, float) + np.array(b, float)) / 2, []
        for x0, p, q in trechos:
            L = float(np.linalg.norm(q - p))
            s = float((meio - p) @ (q - p)) / L
            longe = float(np.linalg.norm(p + s * (q - p) / L - meio))
            if -1e-6 <= s <= L + 1e-6 and longe < DO_EIXO:
                perto.append((longe, x0 + s))
        if perto:
            saida.append(Abertura(nome, min(perto)[1], math.dist(a, b), v1 - v0, (v0 + v1) / 2, raio))
    varias = {n for n in (a.nome for a in saida) if sum(a.nome == n for a in saida) > 1}
    contagem: dict[str, int] = {}
    for k, a in enumerate(sorted(saida, key=lambda a: a.x)):
        contagem[a.nome] = contagem.get(a.nome, 0) + 1
        saida[k] = replace(a, nome=f"{a.nome}, {contagem[a.nome]}ª") if a.nome in varias else a
    return saida


def sem_peca(lancadas: dict[str, list[tuple]], pecas: list[tuple[str, tuple[Abertura, ...]]]) -> list[str]:
    """Os nomes das aberturas de perfis do pórtico, (id, aberturas) em `pecas`, que não caíram em peça nenhuma dele."""
    tem: dict[str, list[str]] = {}
    for i, delas in pecas:
        tem.setdefault(i, []).extend(a.nome for a in delas)
    return sorted({q[0] for i, todas in lancadas.items() if i in tem for q in todas if not any(n == q[0] or n.startswith(q[0] + ", ") for n in tem[i])})      # «AB1, 2ª»


def _mm(v: float) -> str:
    return f"{1000 * v:.0f} mm"


def alturas_dos_tes(s: SecaoAco, a: Abertura, h0: float) -> tuple[float, float]:
    """A do de cima e a do de baixo."""
    return s.h / 2 - a.e - h0 / 2, s.h / 2 + a.e - h0 / 2


def fora(s: SecaoAco, aco: Aco, a: Abertura) -> str:
    """Por que a conta não vale para a abertura neste perfil, ou vazio (3.7)."""
    if s.forma != "I" or s.mesas:
        return "a conta é só do perfil I de mesas iguais"
    raiz, alma = math.sqrt(E / aco.fy), (s.h - 2 * s.tf) / s.tw
    if aco.fy > FY_MAIOR + 1e-6:
        return f"o aço passa de fy = {FY_MAIOR:.0f} MPa"
    if s.b / (2 * s.tf) > MESA * raiz:
        return "a mesa do perfil não é compacta"
    if alma > ALMA * raiz:
        return "a alma do perfil é esbelta demais"
    a0, h0 = a.comprimento, a.altura
    if h0 > 0.70 * s.h + 1e-9:
        return f"a altura passa de 70 % da do perfil ({_mm(0.70 * s.h)})"
    if min(alturas_dos_tes(s, a, h0)) < 0.15 * s.h - 1e-9:
        return f"sobra menos de 15 % da altura do perfil ({_mm(0.15 * s.h)}) em cima ou embaixo dela"
    if a0 / h0 > COMPRIDA + 1e-9:
        return "o comprimento passa de 2,2 vezes a altura"
    if a0 / h0 + 6 * h0 / s.h > 5.6 + 1e-9:
        return "ela é grande demais para o perfil (a0/h0 + 6·h0/d acima de 5,6)"
    if max(a0 / t for t in alturas_dos_tes(s, a, h0)) > 12.0 + 1e-9:
        return "o comprimento passa de 12 vezes a altura do tê"
    menor = max(2 * s.tw, RAIO)
    if not a.redonda and a.raio < menor - 1e-6:
        return f"o raio dos cantos é menor que {_mm(menor)}"
    return ""


def resistencias(s: SecaoAco, aco: Aco, a: Abertura) -> NaAbertura:
    """Eq. 3-6 (momento) e 3-12 e 3-13 com μ = 0 (cortante)."""
    tirada = a.altura * s.tw                                                      # ΔAs
    mm = aco.fy * KN * (s.zx - tirada * (a.altura / 4 + abs(a.e)))
    a0, h0 = a.do_cortante
    tes = alturas_dos_tes(s, a, h0)
    nus = tuple(a0 / t for t in tes)
    vt = [aco.fy * KN * s.tw * t / math.sqrt(3) * min(math.sqrt(6) / (nu + math.sqrt(3)), 1.0) for t, nu in zip(tes, nus)]
    vp = aco.fy * KN * s.tw * s.h / math.sqrt(3)
    vm = min(sum(vt), TETO * vp)
    passos = (ba.Passo("a0", 1000 * a.comprimento, "mm", "Anexo F e DG2"), ba.Passo("h0", 1000 * a.altura, "mm"), ba.Passo("e", 1000 * a.e, "mm"), ba.Passo("ΔAs", 1e4 * tirada, "cm²"),
              ba.Passo("φMm", FI * mm, "kN·m", "DG2, 3-6"), ba.Passo("ν de cima", nus[0]), ba.Passo("ν de baixo", nus[1]), ba.Passo("φVm de cima", FI * vt[0], "kN", "DG2, 3-13"),
              ba.Passo("φVm de baixo", FI * vt[1], "kN"), ba.Passo("φVm", FI * vm, "kN", "DG2, 3-12"))
    return NaAbertura(FI * mm, FI * vm, (FI * vt[0], FI * vt[1]), nus, passos)


def juntos(momento, cortante):
    """Eq. 3-5: a razão R das duas razões."""
    return (momento ** 3 + cortante ** 3) ** (1 / 3)


def com_menos_torcao(s: SecaoAco, aberturas: Iterable[Abertura], lb: float) -> SecaoAco:
    """A seção para a flambagem lateral do trecho destravado `lb` (3.7a4): o J cai com as aberturas. Com várias, as parcelas se somam."""
    parte = sum(a.comprimento * a.altura for a in aberturas) / (lb * (s.h + 2 * s.b)) if lb > 0 else 0.0
    return replace(s, j=s.j * max(1.0 - parte, 0.1) ** 2) if parte else s


def no_trecho(s: SecaoAco, aberturas: Iterable[Abertura], a: float, b: float, lb: float = 0.0) -> SecaoAco:
    """`com_menos_torcao` com as aberturas que tocam o trecho de `a` a `b`; `lb`: o comprimento destravado, quando não é o do trecho."""
    return com_menos_torcao(s, [v for v in aberturas if v.pontas[1] > a and v.pontas[0] < b], lb or b - a)


def geral(perfis) -> list[str]:
    """O aviso da Central com as peças cuja flambagem lateral depende da equação por conferir."""
    nomes = list(dict.fromkeys(p.nome for p in perfis if NOTA_DO_J in p.avisos))
    return [f"{COMECO_DO_J} em {len(nomes)} peça(s), por uma equação ainda não conferida no guia impresso: {', '.join(nomes[:8])}{'…' if len(nomes) > 8 else ''}."] if nomes else []


def _te(s: SecaoAco, altura: float) -> SecaoAco:
    """O tê sem os raios de concordância, a favor da segurança."""
    return secao_t(altura, s.b, s.tw, s.tf)


def _axial(s: SecaoAco, aco: Aco, a: Abertura) -> tuple[float, float, float]:
    """(tração, compressão, excentricidade): as forças que os dois tês levam no centro deles, e quanto esse centro sai do meio da altura (m)."""
    tes = [_te(s, t) for t in alturas_dos_tes(s, a, a.altura)]
    area = sum(t.area for t in tes)
    na_tracao = FI * aco.fy * KN * area
    na_compressao = area * min(ba.compressao(t, aco, a.comprimento, a.comprimento).rd / t.area for t in tes)
    cima, baixo = (t.area * (s.h / 2 - t.h + t.yg) for t in tes)
    centro = (cima - baixo) / area
    return na_tracao, min(na_compressao, na_tracao), abs(centro)


def _no_centro(x: np.ndarray, v: np.ndarray, onde: float) -> np.ndarray:
    """O maior módulo, por combinação, dos dois lados do centro da abertura."""
    lados = [np.array([abs(np.interp(p, x, linha)) for linha in v]) for p in (onde - 1e-6, onde + 1e-6)]
    return np.maximum(*lados)


def _momento_no_centro(x: np.ndarray, m: np.ndarray, vy: np.ndarray, onde: float) -> np.ndarray:
    """O momento entre duas estações com a flecha da parábola, sempre somada em módulo, por combinação."""
    k = int(np.clip(np.searchsorted(x, onde) - 1, 0, len(x) - 2))
    while k and x[k + 1] - x[k] < 1e-9:
        k -= 1
    dx = float(x[k + 1] - x[k])
    q = np.abs(vy[:, k + 1] - vy[:, k]) / dx if dx > 1e-9 else np.zeros(len(m))
    return _no_centro(x, m, onde) + q * max(onde - x[k], 0.0) * max(x[k + 1] - onde, 0.0) / 2


def verificar(pior, s: SecaoAco, aco: Aco, aberturas: list[Abertura], nomes: list[str], x: np.ndarray, n: np.ndarray, vy: np.ndarray, mx: np.ndarray, my: np.ndarray, rd_my: float,
              apoios: Iterable[float] = ()) -> str:
    """Põe em `pior` as conferências das aberturas e devolve por que alguma não tem conta, ou vazio. Combinação × estação: `n` à compressão; `mx` já com o B1 e
    com o sinal, positivo quando traciona em cima; `my` em módulo, com o B1. A carga concentrada é o salto do cortante entre as duas estações do mesmo ponto."""
    fica, vizinhas = [], sorted(aberturas, key=lambda a: a.x)
    for a in vizinhas:
        if porque := fora(s, aco, a):
            fica.append(f"{a.nome}: {porque}")
            continue
        r = resistencias(s, aco, a)
        m, v, my_, sinal = _momento_no_centro(x, mx, vy, a.x), _no_centro(x, vy, a.x), _no_centro(x, my, a.x), np.array([np.interp(a.x, x, linha) for linha in mx])
        axial = np.array([np.interp(a.x, x, linha) for linha in n])
        porque = _perto(s, a, r, x, vy, vizinhas, apoios)
        if porque:
            fica.append(f"{a.nome}: {porque}")
            continue
        parte_n = np.zeros(len(m))
        if np.abs(axial).max() > 1e-3:                                            # D-4404, item 4
            tracao, compressao, sai = _axial(s, aco, a)
            m = m + np.abs(axial) * sai
            parte_n = np.where(axial > 0, axial / compressao, -axial / tracao)
        soma = juntos(m / r.momento, v / r.cortante) + parte_n + my_ / rd_my
        for nome, sd, rd, unidade in ((MOMENTO, m, r.momento, "kN·m"), (CORTANTE, v, r.cortante, "kN")):
            c = int(sd.argmax())
            pior.por(nome, sd[c], rd, unidade, nomes[c], a.nome, a.x, "Anexo F e DG2", r.passos)
        c = int(soma.argmax())
        pior.por(JUNTOS, soma[c], 1.0, "", nomes[c], a.nome, a.x, "Anexo F e DG2, 3-5",
                 (*r.passos, ba.Passo("Msd/φMm", float(m[c] / r.momento)), ba.Passo("Vsd/φVm", float(v[c] / r.cortante)), ba.Passo("Nsd/Nrd", float(parte_n[c])),
                  ba.Passo("My,sd/My,rd", float(my_[c] / rd_my))))
        _coluna(pior, s, aco, a, nomes, sinal, m, axial)
    return "; ".join(fica)


def _concentradas(x: np.ndarray, vy: np.ndarray, menor: float) -> list[float]:
    """As abscissas (m) dos saltos do cortante acima de `menor`. A carga da laje chega em pontos seguidos e parecidos: o salto com outros dois, na mesma combinação e no mesmo
    sentido, de pelo menos metade dele e a até `SERIE`, é dessa carga repartida, e não conta. O par de cargas conta, e a reação de um apoio não esconde a carga vizinha."""
    onde = [k for k in range(len(x) - 1) if x[k + 1] - x[k] < 1e-6]
    if not onde:
        return []
    p, f = x[onde], np.array([vy[:, k + 1] - vy[:, k] for k in onde])              # salto × combinação
    fica = []
    for k, dele in enumerate(f):
        perto = (np.abs(p - p[k]) > 1e-6) & (np.abs(p - p[k]) <= SERIE + 1e-6)
        parecidos = ((f[perto] * np.sign(dele)) >= np.abs(dele) / 2).sum(axis=0)
        if ((np.abs(dele) > menor) & (parecidos < 2)).any():
            fica.append(float(p[k]))
    return fica


def _perto(s, a: Abertura, r: NaAbertura, x, vy, vizinhas, apoios) -> str:
    """3.7b3 e 3.7b6: o apoio, a carga concentrada e a outra abertura perto demais."""
    de, ate = a.pontas
    if any(de - s.h < p < ate + s.h for p in apoios):
        return f"a borda dela fica a menos de {_mm(s.h)} do apoio"
    folga = s.h                                                                   # o guia aceita d/2 numa condição da alma e da mesa que falta conferir (D-4404)
    saltos = _concentradas(x, vy, PEQUENA * r.cortante)
    if perto := [p for p in saltos if de - folga < p < ate + folga]:
        return f"há carga concentrada a {perto[0]:.2f} m do começo da peça, em cima dela ou a menos de {_mm(folga)} da borda".replace(".", ",", 1)
    # o guia (3-37 e 3-38) pede h0, ou 1,5·D na redonda, e a0·u/(1 − u), u = V/φVp; com V até `TETO`, isso não passa de a0, que é o que se pede
    pede = max((1.5 if a.redonda else 1.0) * a.altura, a.comprimento)
    for b in vizinhas:
        if b is a:
            continue
        livre = max(b.pontas[0] - ate, de - b.pontas[1])
        if livre < pede - 1e-6:
            return f"a distância livre até a abertura vizinha é menor que {_mm(pede)}"
    return ""


def _coluna(pior, s: SecaoAco, aco: Aco, a: Abertura, nomes, sinal, m, axial) -> None:
    """3.7a3: o tê comprimido como coluna de comprimento a0, quando ele é esbelto (a0/s acima de 4)."""
    alturas = alturas_dos_tes(s, a, a.altura)
    tes = [_te(s, t) for t in alturas]
    braco = s.h - sum(t.h - t.yg for t in tes)
    for k, (t, em) in enumerate(zip(tes, ("em cima", "embaixo"))):
        if a.redonda or a.comprimento / t.h <= TE_CURTO:
            continue
        comprime = (sinal < 0) == (k == 0)
        forca = np.where(comprime, m / braco, 0.0) + np.maximum(axial, 0.0) * t.area / sum(q.area for q in tes)
        c, rd = int(forca.argmax()), ba.compressao(t, aco, a.comprimento, a.comprimento)
        if forca[c] > 0.0:
            pior.por(TE, forca[c], min(rd.rd, FI * aco.fy * KN * t.area), "kN", nomes[c], f"{a.nome}, {em}: {rd.modo.lower()}", a.x, "Anexo F, DG2 3.7a e 5.3", rd.passos)
