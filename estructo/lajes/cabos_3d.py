"""LP.8: os cabos das lajes protendidas em 3D (a «Vista espacial» da aba Cabos e o IFC), sem Qt.

Tudo sai dos cabos em planta já gerados (`Pavimento.cabos_laje`, LP.5) e das alturas gravadas neles no «Gerar todos»
pela elevação da RPU (`CaboLaje.alturas`, cm acima do fundo LOCAL da laje), como a planta e a elevação da prancha:

- Cada cordoalha é um eixo 3D (m, coordenadas do mundo). Em planta, perto de cada ancoragem as cordoalhas se abrem a
  separação do cabo entre eixos (`CaboLaje.separacao_ancoragens`, 8 cm; uma placa por cordoalha, em pé, lado a lado
  numa linha: a regra do Eng. Rodrigo de 06/12/2026 da LP.6b), retas no trecho reto da ponta (critério reto_ativa/
  reto_passiva, 50 cm) e voltam ao feixe num desvio de 12D (D = o deslocamento lateral real da cordoalha de fora; regras de
  07/12/2026, LP.10b, D-1274), como a planta (`cabos_planta.linhas_do_cabo`); no meio do cabo o feixe fica deitado, cordoalhas encostadas pela capa
  (`protensao_3d.D_CAPA`, 15 mm de PEAD). A curva de volta é a `_suave` do VigaCalc (derivada nula nas pontas).
- Em altura, o eixo de cada cordoalha fica na altura do cabo acima do fundo local: o topo da laje da ocorrência do
  pavimento que contém o ponto (`geometria.solidos.solidos_da_laje`, com rebaixo e nível auxiliar) menos a espessura
  sob o cabo (a «Altura da laje na RPU», senão a da laje: `elevacao_cabos._espessura_no_ponto`).
- Na ponta ativa a cordoalha passa da placa `ponta` m para o macaco (critério «protensao_ponta_protensao», 90 cm,
  como a elevação dos cabos da prancha); na passiva ela termina na cunha (`protensao_3d.PERFIL_ANCORAGEM`). A placa
  fica na ponta do cabo em planta (a face da laje: a RPU vai de borda a borda).
- As ancoragens são o bloco realista do VigaCalc (`protensao.ancoragem_3d`, as mesmas peças e cores da viga
  protendida e da calculadora), em pé, girado para a direção do cabo em planta.

Geometria sempre real (Eng. Rodrigo, 07/12/2026): sem o «multiplicador de excentricidade» da vista espacial do TQS.

Unidades: m (coordenadas), mm (bitola), kN (força).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.geometria import poligonos as pg
from estructo.lajes import cabos_planta as cp
from estructo.lajes import edicao_cabos as ec
from estructo.lajes import elevacao_cabos as el
from estructo.modelo import protensao_lajes as pl
from estructo.protensao.vigacalc import protensao_3d as p3

PASSO = 0.10                                   # m, discretização ao longo do cabo
SEPARACAO_PLACAS = el.SEPARACAO_PLACAS_CM / 100.0     # m, entre eixos das placas (e das cordoalhas abertas)
FEIXE = p3.D_CAPA / 100.0                      # m, entre eixos das cordoalhas encostadas no feixe (capa de PEAD)
PONTA_ATIVA = 0.90                             # m, cordoalha além da placa ativa (critério protensao_ponta_protensao)
CUNHA_PASSIVA = p3.PERFIL_ANCORAGEM["P"][0][1] / 100.0   # m, da face à cunha da passiva (onde a cordoalha acaba)
TOL_PONTO = 0.001                              # m, pontos mais próximos que isto se juntam
PRIMEIRA = -1                                  # `ocorrencia`: a 1ª ocorrência do pavimento (a vista espacial)
AREA_CORDOALHA = {12.7: 98.7, 15.2: 140.0}     # mm², NBR 7483 (CP 190 RB 12,7 e 15,2)


@dataclass(frozen=True)
class Cordoalha3D:
    """Uma cordoalha de um cabo: eixo (m, mundo) da ponta inicial à final (com a ponta para o macaco), o feixe e a
    ocorrência do pavimento."""
    id: str
    cabo_id: str
    feixe: str                    # «F5»
    indice: int                   # cabo dentro da RPU
    cordoalha: int                # 1, 2… dentro do cabo
    pontos: tuple
    bitola: float                 # mm
    forca_p0: float               # kN por cordoalha
    pavimento_id: str
    ocorrencia: int
    laje_id: str = ""             # a laje sob o meio do cabo (o elemento que o contém, no IFC); W.8b: ou a viga
    descricao: str = "Cabo de protensão de laje"    # W.8b: a Description no IFC
    mu: float | None = None       # W.8b: atrito e acomodação (m) próprios (viga); None = os do `Cabos3D`
    acomodacao: float | None = None


@dataclass(frozen=True)
class Ancoragem3D:
    """Placa de uma cordoalha numa ponta: origem na face (m, mundo), `direcao` para dentro (unitário em planta), tipo
    «A» (ativa) ou «P» (passiva)."""
    id: str
    cabo_id: str
    cordoalha: int
    ponta: str                    # inicio | fim
    tipo: str
    origem: tuple
    direcao: tuple
    pavimento_id: str
    ocorrencia: int
    laje_id: str = ""
    deitada: bool = False         # W.8b (viga): a direção maior da placa na horizontal


@dataclass
class Cabos3D:
    cordoalhas: list[Cordoalha3D] = field(default_factory=list)
    ancoragens: list[Ancoragem3D] = field(default_factory=list)
    concreto: list = field(default_factory=list)    # geometria.solidos.Prisma da ocorrência (lajes, vigas, pilares)
    avisos: list[str] = field(default_factory=list)
    # pontas para o macaco (fora do concreto): (id, pontos) por cordoalha ativa, só de vista (fora da colisão)
    pontas: list[tuple[str, tuple]] = field(default_factory=list)
    mu: float | None = None                         # atrito e acomodação (m) para o IFC (`exportar_ifc.cabos_do_edificio`)
    acomodacao: float | None = None


def _suave(t: float) -> float:
    """0 → 1 com derivada nula nas pontas (a `_suave` do VigaCalc)."""
    t = min(max(t, 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def _comprimentos(pts) -> list[float]:
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + math.dist(a, b))
    return s


def _direcao_em(pts, acum, s: float) -> tuple[float, float]:
    """Unitário do trecho da polilinha que contém a abscissa `s`."""
    for k in range(len(pts) - 1):
        if s <= acum[k + 1] + 1e-12 or k == len(pts) - 2:
            a, b = pts[k], pts[k + 1]
            n = max(math.dist(a, b), 1e-12)
            return (b[0] - a[0]) / n, (b[1] - a[1]) / n
    return 1.0, 0.0


def _desvio(cabo, i: int, n: int) -> float:
    """Comprimento (m) do desvio das cordoalhas, sem encolher: `desvio_cordoalhas` × o deslocamento lateral real da
    cordoalha de FORA, da placa (separação do cabo) ao feixe (`FEIXE`); todas fecham no mesmo ponto, como na planta."""
    c = (n - 1) / 2.0
    return cp.razao_do_desvio(cabo) * c * max(cp.separacao_do_cabo(cabo) - FEIXE, 0.0)


def _aberturas(cabo, L: float, n: int) -> dict:
    """Por ponta: (trecho reto, fator k) encolhidos como na planta quando o cabo é curto (≤ 40 % dele por ponta)."""
    maior = max((_desvio(cabo, i, n) for i in range(n)), default=0.0)
    return {p: cp.abertura_da_ponta(cabo, p, L, maior) for p in ("inicio", "fim")}


def peso_aberto(s: float, L: float, abre_inicio: bool, abre_fim: bool, reto: tuple[float, float] = (0.5, 0.5),
                desvio: tuple[float, float] = (0.5, 0.5)) -> float:
    """1 no trecho reto junto de uma ponta com placa, 0 no feixe, curva suave no desvio. `reto` e `desvio` (m): os
    da ponta inicial e da final, já encolhidos."""
    w = 0.0
    for abre, r, (a, t) in ((abre_inicio, s, (reto[0], desvio[0])), (abre_fim, L - s, (reto[1], desvio[1]))):
        if abre:
            w = max(w, 1.0 - _suave((r - a) / t) if t > 0 else float(r <= a + 1e-12))
    return w


def deslocamento_lateral(i: int, n: int, w: float, separacao: float = SEPARACAO_PLACAS) -> float:
    """Desvio (m, à esquerda de quem anda no sentido do cabo) da cordoalha `i` (0…n−1) de `n`: aberta a `separacao`
    (w = 1) ou encostada no feixe a `FEIXE` (w = 0)."""
    c = i - (n - 1) / 2.0
    return c * (FEIXE + (separacao - FEIXE) * w)


def abscissas(cabo, passo: float = PASSO) -> list[float]:
    """As abscissas (m) amostradas: as pontas, o fim do trecho aberto e da transição, os vértices em planta, as
    estações da elevação gravada e o `passo`."""
    pts = [tuple(p) for p in cabo.pontos]
    L = pl.comprimento_do_cabo(cabo)
    n_c = max(1, int(cabo.cordoalhas))
    ab = _aberturas(cabo, L, n_c)
    xs = {0.0, L, *_comprimentos(pts)}
    for i in range(n_c):
        d = _desvio(cabo, i, n_c)
        xs |= {ab["inicio"][0], ab["inicio"][0] + d * ab["inicio"][1], L - ab["fim"][0], L - ab["fim"][0] - d * ab["fim"][1]}
    xs |= {f * L for f, _h in (cabo.alturas or [])}
    n = max(1, int(math.ceil(L / passo)))
    xs |= {L * k / n for k in range(n + 1)}
    saida = []
    for x in sorted(min(max(x, 0.0), L) for x in xs):
        if not saida or x - saida[-1] > TOL_PONTO:          # pontos a menos de 1 mm: um só (eixo da barra válido)
            saida.append(x)
    if L - saida[-1] > 1e-12:
        saida[-1] = L if L - saida[-1] <= TOL_PONTO else saida[-1]
        if saida[-1] != L:
            saida.append(L)
    return saida


class _Topos:
    """Topo das lajes de uma ocorrência do pavimento, por ponto em planta (o prisma da laje que contém o ponto)."""

    def __init__(self, prismas):
        self.prismas = [p for p in prismas if p.tipo == "Laje"]

    def topo(self, p, aceitas: set | None = None, preferida: str | None = None) -> tuple[float, str] | None:
        """`aceitas`: só as lajes (ids) na altura da laje da RPU (VI.10d5f, D-1519), `preferida` a da RPU."""
        achados = [(q.z1, q.elemento_id) for q in self.prismas
                   if (aceitas is None or q.elemento_id in aceitas)
                   and pg.ponto_no_poligono(tuple(p), q.contorno) != pg.FORA]
        return next((a for a in achados if a[1] == preferida), achados[0] if achados else None)


def ocorrencias(edificio, pavimento) -> dict[int, list]:
    """Prismas de concreto (geometria.solidos.Prisma) das lajes e vigas de cada ocorrência do pavimento."""
    from estructo.geometria import solidos as so
    por: dict[int, list] = {}
    for lj in pavimento.lajes:
        for p in so.solidos_da_laje(edificio, lj, pavimento.id, pavimento.aberturas):
            por.setdefault(p.ocorrencia, []).append(p)
    for v in pavimento.vigas:
        for p in so.solidos_da_viga(edificio, v, pavimento.id):
            por.setdefault(p.ocorrencia, []).append(p)
    return por


def pilares_da_ocorrencia(edificio, z0: float, z1: float) -> list:
    """Os lances de pilar que cruzam a faixa de cotas [z0, z1], cortados nela (hospedeiros na vista e na colisão)."""
    from dataclasses import replace

    from estructo.geometria import solidos as so
    saida = []
    for pilar in edificio.pilares:
        for p in so.solidos_do_pilar(edificio, pilar):
            if p.z1 > z0 + 1e-6 and p.z0 < z1 - 1e-6:
                saida.append(replace(p, z0=max(p.z0, z0), z1=min(p.z1, z1)))
    return saida


def cobrimento_dos_cabos(edificio) -> float:
    """m: o cobrimento nominal da laje protendida (NBR 6118, tabela 7.2, linha laje de concreto protendido, pela CAA de
    projeto do edifício), à cordoalha (o C3 da verificação de colisões)."""
    from estructo.normas.durabilidade_6118 import cobrimento_nominal
    try:
        return cobrimento_nominal(str(getattr(edificio, "caa_projeto", "") or "II"), "laje",
                                  getattr(edificio, "norma", ""), protendido=True).valor / 1000.0
    except (ValueError, IndexError, KeyError):
        return 0.030                                   # CAA II, o padrão do edifício novo


def cabos_3d(edificio, pavimento, ocorrencia: int | None = None, ponta: float = PONTA_ATIVA,
             direcao: str | None = None, passo: float = PASSO,
             concreto: bool = True) -> Cabos3D:
    """Cordoalhas, ancoragens e concreto dos cabos do pavimento em 3D. `ocorrencia`: só essa (`PRIMEIRA` = a 1ª, na
    vista espacial); None = todas (o IFC). `direcao`: só os cabos de uma direção. Cabos sem perfil gravado (avulsos não
    gerados pela elevação) ficam no aviso."""
    saida = Cabos3D()
    por_oc = ocorrencias(edificio, pavimento)
    if not por_oc:
        saida.avisos.append(f"{pavimento.nome}: sem lajes no 3D")
        return saida
    escolhidas = sorted(por_oc) if ocorrencia is None else [ocorrencia if ocorrencia in por_oc else min(por_oc)]
    # (`PRIMEIRA` ou uma ocorrência que não existe: a 1ª)
    rpus = {r.id: r for r in getattr(pavimento, "rpus", []) or []}
    cabos = [c for c in getattr(pavimento, "cabos_laje", []) or [] if direcao is None or c.direcao == direcao]
    for oc in escolhidas:
        prismas = por_oc[oc]
        topos = _Topos(prismas)
        ref = max((p.z1 for p in topos.prismas), default=0.0)       # o topo da ocorrência
        if concreto:
            fundo = min(p.z0 for p in prismas)
            pecas = list(prismas) + pilares_da_ocorrencia(edificio, fundo, ref)
            saida.concreto += pecas
        for cabo in cabos:
            _um_cabo(saida, cabo, rpus.get(cabo.rpu_id), pavimento, topos, oc, ponta, passo,
                     len(escolhidas) > 1)
    return saida


def _avisar(saida: Cabos3D, texto: str) -> None:
    if texto not in saida.avisos:                    # uma vez por cabo, não por ocorrência
        saida.avisos.append(texto)


def _id_unico(saida: Cabos3D, base: str) -> str:
    usados = {c.id for c in saida.cordoalhas}
    cid, k = base, 2
    while cid in usados:                            # avulsos com o mesmo número
        cid, k = f"{base} #{k}", k + 1
    return cid


def _um_cabo(saida: Cabos3D, cabo, rpu, pavimento, topos: _Topos, oc: int, ponta: float,
             passo: float, multiplas: bool = False) -> None:
    pts = [tuple(map(float, p)) for p in cabo.pontos]
    L = pl.comprimento_do_cabo(cabo)
    feixe = cp.nome_do_feixe(int(cabo.numero))
    rotulo = f"{feixe}.{cabo.indice}" if cabo.rpu_id else f"{feixe} (avulso)"
    if len(pts) < 2 or L <= 0:
        return
    if not cabo.alturas:
        _avisar(saida, f"{rotulo}: sem perfil gravado (gere os cabos pela elevação da RPU)")
        return
    acum = _comprimentos(pts)
    xs = abscissas(cabo, passo)
    # altura do fundo (m) e laje em cada abscissa; fora de laje (sobre a viga), a da última laje achada
    fundos, laje_meio, ultimo = [], "", None
    from estructo.lajes import elevacao_rpu as er
    ref = er.laje_da_rpu(pavimento, rpu) if rpu is not None else None
    aceitas = {la.id for la in pavimento.lajes if er.na_altura_da_laje(la, ref)} if ref is not None else None
    for s in xs:
        p = ec.ponto_em(pts, s)
        achado = topos.topo(p, aceitas, ref.id if ref is not None else None)
        esp = el._espessura_no_ponto(pavimento, rpu, p, s)
        if achado is not None and esp is not None:
            ultimo = achado[0] - esp / 100.0
        fundos.append(ultimo)
        if achado is not None and abs(s - L / 2) <= max(passo, 1e-9) and not laje_meio:
            laje_meio = achado[1]
    if all(f is None for f in fundos):
        _avisar(saida, f"{rotulo}: fora das lajes do pavimento")
        return
    primeiro = next(f for f in fundos if f is not None)
    fundos = [primeiro if f is None else f for f in fundos]      # o começo fora de laje: a 1ª achada
    n = max(1, int(cabo.cordoalhas))
    tipos = {"inicio": cabo.ancoragem_inicio, "fim": cabo.ancoragem_fim}
    com_placa = {k: v in ("Ativa", "Passiva") for k, v in tipos.items()}
    p0 = float(cabo.forca_p0 or 0.0) / n
    zs = []
    for s, fundo in zip(xs, fundos):
        h = ec.altura_em(cabo, s / L)
        zs.append(fundo + (h or 0.0) / 100.0)
    ab = _aberturas(cabo, L, n)
    sep = cp.separacao_do_cabo(cabo)
    for i in range(n):
        eixo = []
        d = _desvio(cabo, i, n)
        reto = (ab["inicio"][0], ab["fim"][0])
        desvio = (d * ab["inicio"][1], d * ab["fim"][1])
        for s, z in zip(xs, zs):
            ux, uy = _direcao_em(pts, acum, s)
            t = deslocamento_lateral(i, n, peso_aberto(s, L, com_placa["inicio"], com_placa["fim"], reto, desvio), sep)
            x, y = ec.ponto_em(pts, s)
            eixo.append((x - t * uy, y + t * ux, z))
        # pontas: ativa passa da placa `ponta` m (fora do concreto, para o macaco); passiva acaba na cunha
        cid = _id_unico(saida, f"{rotulo} C{i + 1}" + (f" @{oc}" if multiplas else ""))
        for nome, k, sinal in (("inicio", 0, 1.0), ("fim", -1, -1.0)):
            a = eixo[k]
            ux, uy = _direcao_em(pts, acum, 0.0 if k == 0 else L)
            dx, dy = sinal * ux, sinal * uy                      # para dentro
            if com_placa[nome]:
                saida.ancoragens.append(Ancoragem3D(f"{cid}:{nome}", cabo.id, i + 1, nome,
                                                    "A" if tipos[nome] == "Ativa" else "P", a, (dx, dy),
                                                    pavimento.id, oc, laje_meio))
            if tipos[nome] == "Ativa" and ponta > 0:
                fora = (a[0] - dx * ponta, a[1] - dy * ponta, a[2])
                saida.pontas.append((f"{cid}:ponta-{nome}", (fora, a) if k == 0 else (a, fora)))
            elif tipos[nome] == "Passiva":
                dentro = (a[0] + dx * CUNHA_PASSIVA, a[1] + dy * CUNHA_PASSIVA, a[2])
                if k == 0:
                    eixo = [dentro] + [q for q in eixo[1:] if math.dist(q[:2], a[:2]) > CUNHA_PASSIVA + 1e-6]
                else:
                    eixo = [q for q in eixo[:-1] if math.dist(q[:2], a[:2]) > CUNHA_PASSIVA + 1e-6] + [dentro]
        saida.cordoalhas.append(Cordoalha3D(cid, cabo.id, feixe, int(cabo.indice), i + 1, tuple(eixo),
                                            float(cabo.bitola), p0, pavimento.id, oc, laje_meio))


# --- ancoragens: o bloco do VigaCalc girado para a direção do cabo ------------------------------------------------
def base_em_pe(direcao) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(A, B, U) da placa em pé: a (13 cm) na vertical, b na horizontal, u para dentro; A × B = U."""
    U = np.array([float(direcao[0]), float(direcao[1]), 0.0])
    U /= max(np.linalg.norm(U), 1e-12)
    A = np.array([0.0, 0.0, 1.0])
    B = np.cross(U, A)
    return A, B, U


def base_da_placa(an: Ancoragem3D) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(A, B, U) da placa: em pé, ou deitada (o giro de 90° em torno do cabo: a na horizontal, b na vertical)."""
    A, B, U = base_em_pe(an.direcao)
    return (B, -A, U) if an.deitada else (A, B, U)


def malhas_da_ancoragem(an: Ancoragem3D) -> list[tuple[str, np.ndarray, np.ndarray]]:
    """(material, vértices m no mundo, triângulos) das peças da ancoragem (`ancoragem_3d.pecas_locais`, cm locais)."""
    from estructo.protensao import ancoragem_3d as a3
    A, B, U = base_da_placa(an)
    o = np.asarray(an.origem, dtype=np.float64)
    saida = []
    for mat, v, t in a3.pecas_locais(an.tipo):
        g = o + (v[:, :1] * A + v[:, 1:2] * B + v[:, 2:3] * U) / 100.0
        saida.append((mat, g, t))
    return saida


def malhas_juntas(ancoragens) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """As peças de todas as ancoragens juntas por material (uma malha por material: a vista do pavimento inteiro
    teria milhares de atores)."""
    por: dict[str, list] = {}
    for an in ancoragens:
        for mat, v, t in malhas_da_ancoragem(an):
            por.setdefault(mat, []).append((v, t))
    saida = {}
    for mat, partes in por.items():
        vs, ts, base = [], [], 0
        for v, t in partes:
            vs.append(v)
            ts.append(t + base)
            base += len(v)
        saida[mat] = (np.vstack(vs), np.vstack(ts))
    return saida


def area_da_cordoalha(bitola: float) -> float:
    """mm² da cordoalha (NBR 7483); bitola fora da tabela: a do círculo (a favor da segurança na força por área)."""
    k = min(AREA_CORDOALHA, key=lambda b: abs(b - float(bitola)))
    return AREA_CORDOALHA[k] if abs(k - float(bitola)) < 0.05 else math.pi * float(bitola) ** 2 / 4.0
