"""MET.25b: os cordões de uma solda lançada no modelo e a resistência deles pela NBR 8800:2024 (6.2.5), com o metal-base ao lado. Sem Qt.

O contato entre as duas peças dá as linhas da solda; o grupo de linhas recebe a força e o momento como corpo rígido, pelo método elástico vetorial
(Salmon, Johnson e Malhas, «Steel Structures», 5ª ed., 5.18): f = F/L + θ × r, com J·θ = M. A resultante no ponto mais solicitado compara-se com a
resistência do filete sem o ganho da força transversal, que o método elástico não permite somar (D-3410). Coordenadas em m, espessuras em mm,
forças em kN; a força no cordão, em kN/m.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import ligacoes as lig
from estructo.aco.barras import Passo
from estructo.aco.materiais import GAMA_A1, GAMA_A2, Aco
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import pecas_soldadas as ps

FW = {"E60XX": lig.ELETRODOS["E60"], "E70XX": lig.ELETRODOS["E70"], "E80XX": lig.ELETRODOS["E80"]}
NA_BORDA = 0.0010                # m: a borda do contato que é borda das duas peças não tem canto onde depositar o filete
ENTRA = 0.80                     # m: até onde a ponta de uma barra pode entrar na outra peça
INCLINADA = 0.17                 # cosseno: a barra a menos de 10° da face não se apara nela
FUNDA = 100.0                    # mm: mais que isto atrás da solda é o comprimento da peça, não a parede dela
MENOR = 0.0005                   # m: trecho de cordão que não conta
QUINA = 0.5                        # seno do ângulo: acima, o canto é vivo; abaixo, é um pedaço do raio
FINA = 1.10                      # o contato é a ponta de uma chapa se um lado dele é a espessura dela
ABERTA = 15.5                    # graus: até 15 (D-3691) a borda no esquadro ainda encosta na mesa inclinada da altura variável (D-3418); o meio grau é do arredondamento
FRESTA = 1.6                     # mm: a abertura na raiz do filete que passa disto se desconta da perna (AWS D1.1)
SEM_CANTO = "as duas peças terminam juntas e não sobra canto para o filete"
FRESTA_MAXIMA = 5.0              # mm: acima, o AWS D1.1 não aceita o filete sem encher a raiz


class SemConta(ValueError):
    """Por que a solda não se verifica aqui."""


@dataclass(frozen=True)
class Regiao:
    """Onde duas peças se encostam: o polígono no plano (o, x, y) e as faces inteiras de cada uma."""
    o: np.ndarray
    x: np.ndarray
    y: np.ndarray
    poligono: object
    faces: tuple                                     # os dois polígonos, no mesmo plano
    na_ponta: tuple[bool, bool]                      # a face é a do corte do perfil ou da chapa?
    abertura: float = 0.0                            # graus entre as duas faces: a borda da chapa na mesa inclinada
    quina: object = None                             # `ponta_inclinada.Quina`: só uma quina da borda toca a face (D-3928)
    rasgada: bool = False                            # a chapa passa no rasgo desta parede do tubo: `aplicacoes.ponta_rasgada` (D-4354)

    @property
    def normal(self) -> np.ndarray:
        return np.cross(self.x, self.y)

    def ponto(self, q) -> np.ndarray:
        return self.o + q[0] * self.x + q[1] * self.y


@dataclass(frozen=True)
class Cordao:
    """Uma linha de solda. `parede`: mm de chapa ou de mesa que ela solda, já dividida com a do outro lado; `fundos`: a espessura de cada peça
    atrás da solda, mm (0: não limita)."""
    a: np.ndarray
    b: np.ndarray
    normal: np.ndarray
    parede: float
    fundos: tuple[float, float]
    sobreposta: bool = False
    abertura: float = 0.0                            # graus que o diedro da solda passa de 90, no lado mais aberto
    fresta: float = 0.0                              # mm, na raiz
    limite: float = 0.0                              # mm: a maior perna que cabe ali; 0: não limita

    def garganta(self, perna: float) -> float:
        """mm do filete, da raiz à face dele: perna · cos(ψ/2) no diedro ψ. No lado fechado seria maior, e fica a do aberto."""
        perna = min(perna, self.limite or perna)
        return (perna - (self.fresta if self.fresta > FRESTA else 0.0)) * math.cos(math.radians((90.0 + self.abertura) / 2))

    @property
    def comprimento(self) -> float:
        return float(np.linalg.norm(self.b - self.a))


@dataclass
class Grupo:
    """Os cordões de uma solda entre duas peças."""
    cordoes: list[Cordao]
    da_chapa: bool                                   # a parede soldada é a de uma chapa; a do perfil se verifica com a barra
    aviso: str = ""
    centro: np.ndarray = field(init=False)
    comprimento: float = field(init=False)           # m

    def __post_init__(self) -> None:
        L = np.array([c.comprimento for c in self.cordoes])
        self.comprimento = float(L.sum())
        self.centro = sum(c.comprimento * (c.a + c.b) / 2 for c in self.cordoes) / self.comprimento

    def inercia(self) -> np.ndarray:
        """∫(r²·I − r⊗r)ds em volta do centro."""
        J = np.zeros((3, 3))
        for c in self.cordoes:
            m, d, L = (c.a + c.b) / 2 - self.centro, c.b - c.a, c.comprimento
            s = L * np.outer(m, m) + L * np.outer(d, d) / 12
            J += np.trace(s) * np.eye(3) - s
        return J

    def forcas(self, F: np.ndarray, M: np.ndarray, garganta: float) -> np.ndarray:
        """kN/m em cada ponta de cada cordão: combinação × ponta × 3. `M` em volta do centro; `garganta` em m."""
        J = self.inercia()
        w, v = np.linalg.eigh(J)
        firme = w > 1e-6 * max(float(w.max()), 1e-30)
        inverso = (v[:, firme] / w[firme]) @ v[:, firme].T
        teta = M @ inverso
        r = np.array([p - self.centro for c in self.cordoes for p in (c.a, c.b)])
        f = F[:, None, :] / self.comprimento + np.cross(teta[:, None, :], r[None])
        solto = M @ v[:, ~firme]                     # em volta de um cordão só, quem resiste é a seção da garganta: W = L·a²/6
        extra = 6 * np.linalg.norm(solto, axis=1) / (self.comprimento * garganta)
        modulo = np.linalg.norm(f, axis=2, keepdims=True)
        normais = np.repeat([c.normal for c in self.cordoes], 2, axis=0)            # sem força nenhuma, a flexão da garganta puxa pela normal
        return np.where(modulo > 1e-9, f * (1 + extra[:, None, None] / np.maximum(modulo, 1e-9)), extra[:, None, None] * normais[None])


# --- o contato ----------------------------------------------------------------------------------------------------------
def inteiros(prismas) -> list:
    """Os trechos seguidos do mesmo perfil no mesmo eixo viram um só: o pilar de dois lances não tem ponta no pavimento."""
    saida: list = []
    for p in sorted(prismas, key=lambda p: (p.id, p.s0)):
        q = saida[-1] if saida else None
        if q is not None and q.id == p.id and q.secao == p.secao and np.allclose(q.R, p.R) and np.allclose(q.local(p.origem), 0.0, atol=1e-4) and \
                abs(q.s1 - p.s0) <= pa.CONTATO and p.nome and not (p.secao1 or q.secao1):
            saida[-1] = replace(q, s1=p.s1, n1=p.n1)
        else:
            saida.append(p)
    return saida


def _normal(f: np.ndarray) -> np.ndarray:
    n = np.cross(f, np.roll(f, -1, 0)).sum(0)
    return n / max(float(np.linalg.norm(n)), 1e-15)


def _abertura(p, j: int, n: np.ndarray, m: np.ndarray, desvio: float) -> float:
    """Graus entre a borda `j` da chapa `p` (normal `n`) e a mesa de normal `m`, inclinada só ao longo da espessura da chapa; 0 se elas não se encostam assim.
    `desvio`: m, do meio da borda ao plano da mesa."""
    if j < 2 or abs(float(m @ np.cross(p.R[:, 0], n))) > 0.01:
        return 0.0
    graus = math.degrees(math.acos(min(abs(float(n @ m)), 1.0)))
    return graus if graus <= ABERTA and abs(desvio) <= pa.CONTATO + (p.s1 - p.s0) / 2 * math.tan(math.radians(graus)) else 0.0


def _na_mesa_inclinada(a, b) -> list[Regiao]:
    """A borda da chapa, cortada no esquadro, na mesa do perfil de altura variável: o contato se lê no plano da borda."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    saida = []
    for chapa, perfil, vira in ((a, b, False), (b, a, True)):
        if chapa.nome or not perfil.nome or not perfil.secao1:
            continue
        for j, f in enumerate(chapa.faces):
            n, meio, juntas = _normal(f), f.mean(0), {}
            for g in perfil.faces[2:]:
                m = _normal(g)
                if abs(float(n @ m)) < 0.9999 and (graus := _abertura(chapa, j, n, m, float((g[0] - meio) @ m))):
                    juntas.setdefault(round(graus, 2), [graus]).append(g)
            x = chapa.R[:, 0]                        # a espessura
            y = np.cross(n, x)
            for graus, *faces in juntas.values():
                plano = lambda g: Polygon([((p - meio) @ x, (p - meio) @ y) for p in g]).buffer(0)  # noqa: B023, E731
                A, B = plano(f), unary_union([plano(g) for g in faces])
                corte = A.intersection(B)
                for q in getattr(corte, "geoms", [corte]):
                    if q.geom_type == "Polygon" and q.area > 1e-6:
                        saida.append(Regiao(meio, x, y, q, (B, A) if vira else (A, B), (False, False), graus))
    return saida


def regioes(a, b) -> list[Regiao]:
    """Os planos em que os dois prismas se encostam (até `pa.CONTATO`, D-3202)."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    if np.any(a.caixa[0] > b.caixa[1] + pa.CONTATO) or np.any(b.caixa[0] > a.caixa[1] + pa.CONTATO):
        return []
    planos: list[list] = []                          # [o, x, y, faces de a, faces de b, na ponta de a, de b]
    faces_b = [(g, _normal(g)) for g in b.faces]
    for i, f in enumerate(a.faces):
        n = _normal(f)
        for j, (g, m) in enumerate(faces_b):
            if abs(float(n @ m)) < 0.9999 or abs(float((g[0] - f[0]) @ n)) > pa.CONTATO:
                continue
            for q in planos:
                if abs(abs(float(np.cross(q[1], q[2]) @ n)) - 1) < 1e-4 and abs(float((f[0] - q[0]) @ n)) < 1e-4:
                    break
            else:
                x = max(np.roll(f, -1, 0) - f, key=lambda d: float(d @ d))
                x = x / np.linalg.norm(x)
                q = [f[0], x, np.cross(n, x), {}, {}, False, False]
                planos.append(q)
            q[3][i], q[4][j] = f, g
            q[5], q[6] = q[5] or i < 2, q[6] or j < 2
    saida = []
    for o, x, y, fs, gs, pa_, pb in planos:
        def junto(faces):
            return unary_union([Polygon([((p - o) @ x, (p - o) @ y) for p in f]).buffer(0) for f in faces])  # noqa: B023
        A, B = junto(fs.values()), junto(gs.values())
        corte = A.intersection(B)
        partes = [g for g in getattr(corte, "geoms", [corte]) if g.geom_type == "Polygon" and g.area > 1e-6]
        saida += [Regiao(o, x, y, g, (A, B), (pa_, pb)) for g in partes]
    return saida + _na_mesa_inclinada(a, b)


def _cortado(p, k: int, t: float, n: tuple):
    """A barra encurtada de `t` na ponta `k`, com a normal `n` no corte; na altura variável, com a seção que ela tem ali."""
    s = p.s0 + t if k == 0 else p.s1 - t
    ali = {}
    if p.secao1:
        x = (s - p.s0) / (p.s1 - p.s0)
        ali = {"secao" if k == 0 else "secao1": tuple(map(tuple, (np.array(p.secao) * (1 - x) + np.array(p.secao1) * x).tolist()))}
    return replace(p, s0=s, n0=n, **ali) if k == 0 else replace(p, s1=s, n1=n, **ali)


def _meio_da_altura(secao) -> float:
    v = [c[1] for c in secao]
    return (min(v) + max(v)) / 2


def aparado(p, q):
    """A barra `p` cuja ponta entra na peça `q` (o eixo lançado até o eixo do pilar), cortada na face de `q` em que ela aparece; None se nenhuma
    ponta entra."""
    if not p.nome:
        return None
    meios = (_meio_da_altura(p.secao), _meio_da_altura(p.secao1)) if p.secao1 else (0.0, 0.0)      # o corte da altura variável passa pelo meio dela
    for k, (s, X) in enumerate(((p.s0, p.R[:, 0]), (p.s1, -p.R[:, 0]))):
        ponta = p.origem + s * p.R[:, 0] + meios[k] * p.R[:, 2]
        saidas = []
        for f in q.faces if q.nome else q.faces[:2]:           # da chapa, só as faces grandes: na borda dela ninguém se apara
            n = _normal(f)
            cos = float(n @ X)
            if abs(cos) < INCLINADA:
                continue
            t = float((f[0] - ponta) @ n) / cos
            if -pa.CONTATO < t < min(ENTRA, p.s1 - p.s0) and float(pa._do_poligono((ponta + t * X)[None], f)[0]) < pa.CONTATO:
                saidas.append((t, tuple(float(c) for c in n @ p.R)))
        if saidas:
            t, n = max(saidas)
            return _cortado(p, k, t, n)
    return None


def _vetorial(u, v) -> float:
    return float(u[0] * v[1] - u[1] * v[0])


def _retas(poligono) -> list[tuple[np.ndarray, np.ndarray]]:
    """Os lados do contorno, com os pontos alinhados juntos."""
    p = np.array(poligono.exterior.coords)[:-1]
    p = p[np.linalg.norm(p - np.roll(p, 1, 0), axis=1) > 1e-6]                      # a quina que só toca a outra face sai duas vezes no mesmo lugar
    fica = [k for k in range(len(p)) if abs(_vetorial(p[k] - p[k - 1], p[(k + 1) % len(p)] - p[k])) > 1e-9]
    p = p[fica]
    return [(p[k], p[(k + 1) % len(p)]) for k in range(len(p))]


def _para_dentro(poligono, a, b) -> np.ndarray:
    from shapely.geometry import Point
    d = (b - a) / np.linalg.norm(b - a)
    n = np.array([-d[1], d[0]])
    return n if poligono.contains(Point(*((a + b) / 2 + 1e-5 * n))) else -n


def _parede(poligono, a, b) -> float:
    """m de material no contato, para dentro do lado a-b: a espessura da chapa, da alma ou da mesa que se solda ali."""
    from shapely.geometry import LineString, Point
    n = _para_dentro(poligono, a, b)
    melhor = math.inf
    for t in (0.1, 0.25, 0.5, 0.75, 0.9):
        p = a + t * (b - a) + 1e-6 * n
        corte = poligono.intersection(LineString([p, p + 10 * n]))
        partes = [g for g in getattr(corte, "geoms", [corte]) if g.geom_type == "LineString" and g.distance(Point(*p)) < 1e-5]
        melhor = min(melhor, *(g.length for g in partes)) if partes else melhor
    return melhor + 1e-6


def _fundo(prisma, p: np.ndarray, n: np.ndarray) -> float:
    """mm da peça atrás do ponto do contato, na direção da normal; 0 se não há ou se a peça segue por ali."""
    t = 1000 * max((v - u for u, v in prisma.trechos(p, n) if u < pa.CONTATO + 0.001 and v > -pa.CONTATO - 0.001), default=0.0)
    return t if t <= FUNDA else 0.0


def _curtos(retas, paredes) -> list[bool]:
    """Os lados que são a ponta de uma parede (a borda da mesa, o topo da chapa), onde «dois lados» não solda."""
    n = len(retas)
    d = [(q - p) / np.linalg.norm(q - p) for p, q in retas]
    vivo = [abs(_vetorial(d[k - 1], d[k])) > QUINA for k in range(n)]             # no começo do lado; o pedaço do raio entre alma e mesa não tem
    saida = []
    for k, (p, q) in enumerate(retas):
        c = 1000 * float(np.linalg.norm(q - p))
        saida.append((vivo[k] or vivo[(k + 1) % n]) and c < 0.999 * paredes[k] and c <= FINA * min(paredes[k - 1], paredes[(k + 1) % n]))
    return saida


def _no_encosto(r: Regiao, *pontos) -> bool:
    """Os pontos estão todos na região?"""
    from shapely.geometry import Point
    return all(abs(float((q - r.o) @ r.normal)) < NA_BORDA and r.poligono.distance(Point(float((q - r.o) @ r.x), float((q - r.o) @ r.y))) < NA_BORDA for q in pontos)


def _redondo(retas) -> bool:
    """Muitos lados e nenhum grande: o círculo. O perfil I com os raios também tem muitos, mas as mesas e a alma são grandes."""
    c = [float(np.linalg.norm(q - p)) for p, q in retas]
    return len(c) > 12 and max(c) < 2 * sum(c) / len(c)


def _no_raio(prisma, *pontos) -> bool:
    """Os pontos estão todos na mesma linha em que começa o raio (ou o canto vivo) entre a alma e a mesa? Ali a outra peça segue por cima do raio, sem lugar para o filete."""
    s = np.array(prisma.secao, float)
    if not prisma.nome or prisma.secao1:
        return False
    d = np.roll(s, -1, 0) - s                                                      # o lado que sai de cada vértice
    antes = np.roll(d, 1, 0)
    giro = antes[:, 0] * d[:, 1] - antes[:, 1] * d[:, 0]
    area = float((s[:, 0] * np.roll(s[:, 1], -1) - s[:, 1] * np.roll(s[:, 0], -1)).sum())
    dentro = s[giro * np.sign(area) < -1e-12]
    return any(all(float(np.linalg.norm(v - prisma.local(q)[1:])) < NA_BORDA for q in pontos) for v in dentro)


def _do_travejamento(r: Regiao, retas, a, b, lados: str) -> list[int]:
    """MET.14l2h: os lados em que se chega com o eletrodo na chapa que vai de um perfil a outro. Entre as costas, os dois ao longo do perfil, que os outros
    ficam dentro do vão; por fora, todos menos o que dá para o vão, debaixo da chapa."""
    perfil, chapa = (a, b) if a.nome else (b, a)
    if not perfil.nome or chapa.nome:
        raise SemConta("estes lados são da chapa soldada num perfil")
    eixo, meio = perfil.R[:, 0], np.mean([q for f in chapa.faces for q in f], axis=0)
    aqui, saida = np.mean([r.ponto((p + q) / 2) for p, q in retas], axis=0), []
    for k, (p, q) in enumerate(retas):
        A, B = r.ponto(p), r.ponto(q)
        ao_longo = abs(float((B - A) @ eixo)) > 0.9 * float(np.linalg.norm(B - A))
        no_vao = ao_longo and float(((A + B) / 2 - aqui) @ (meio - aqui - float((meio - aqui) @ eixo) * eixo)) > 0
        if ao_longo if lados == ps.AO_LONGO else not no_vao:
            saida.append(k)
    return saida


def grupos(a, b, lados: str, rs: list[Regiao] | None = None) -> list[Grupo]:
    """Os cordões entre os prismas `a` e `b`, em todos os contatos ou só nos `rs`. Mais de um grupo: jeitos diferentes de ler «dois lados», e vale o pior."""
    from shapely.geometry import LineString
    rs = regioes(a, b) if rs is None else rs
    if not rs:
        return []
    opcoes: list[list[Cordao]] = [[]]
    da_chapa = False
    sem_canto = 0
    for r in rs:
        retas = _retas(r.poligono)
        finas = [1000 * _parede(r.poligono, *q) for q in retas]
        chapas = [1000 * (p.s1 - p.s0) for p in (a, b) if not p.nome]
        menor = min(finas)
        ponta_de_perfil = any(p.nome and na_ponta for p, na_ponta in zip((a, b), r.na_ponta))
        de_chapa = not ponta_de_perfil and any(menor <= FINA * t for t in chapas)
        da_chapa |= de_chapa
        estreita = ponta_de_perfil or de_chapa
        curtos = _curtos(retas, finas)
        fechado = any(p.vazio and na_ponta for p, na_ponta in zip((a, b), r.na_ponta)) or _redondo(retas)      # a ponta do tubo; na parede dele, a chapa tem dois lados

        def cordao(k: int, parede: float, desvio=0.0, r=r, retas=retas, estreita=estreita, menor=menor):
            nonlocal sem_canto
            p, q = retas[k]
            reta = LineString([p, q])
            if all(f.exterior.buffer(NA_BORDA).contains(reta) if f.geom_type == "Polygon" else False for f in r.faces):
                sem_canto += 1
                return []
            if any(_no_encosto(x, r.ponto(p), r.ponto(q)) for x in rs if x is not r) or \
                    any(_no_raio(x, r.ponto(p), r.ponto(q)) for x, na_ponta in zip((a, b), r.na_ponta) if not na_ponta):       # entre a mesa e a alma
                return []
            dentro = r.ponto((p + q) / 2 + 0.001 * _para_dentro(r.poligono, p, q))
            return [Cordao(r.ponto(p + desvio), r.ponto(q + desvio), r.normal, parede, (_fundo(a, dentro, r.normal), _fundo(b, dentro, r.normal)), not estreita,
                           r.abertura, menor * math.tan(math.radians(r.abertura)))]
        if lados == ps.UM_LADO and (fechado or any(p.vazio for p in (a, b))):
            raise SemConta("solda de um lado só em perfil fechado ou redondo")
        if lados == ps.CONTORNO or fechado:
            for op in opcoes:
                for k in range(len(retas)):
                    op += cordao(k, finas[k] / 2)
        elif lados in (ps.AO_LONGO, ps.TRES_LADOS):
            ficam = _do_travejamento(r, retas, a, b, lados)
            for op in opcoes:
                for k in ficam:
                    op += cordao(k, finas[k] / 2)
        elif lados == ps.DOIS_LADOS:
            if estreita:
                novos = [[c for k in range(len(retas)) if not curtos[k] for c in cordao(k, finas[k] / 2)]]
            elif len(retas) == 4:
                novos = [[c for k in ks for c in cordao(k, finas[k] / 2)] for ks in ((0, 2), (1, 3))]
            else:
                raise SemConta("dois lados de um contato que não é retangular")
            opcoes = [op + n for op in opcoes for n in novos]
        else:
            longos = [k for k in range(len(retas)) if not curtos[k]]
            if not estreita or len(retas) != 4 or len(longos) != 2:
                raise SemConta("solda de um lado só fora da borda de uma chapa")
            # o desvio de meia espessura até o eixo da chapa não entra: as peças vizinhas impedem que ela gire em volta do cordão
            k, outro = longos
            meio = (sum(retas[outro]) - sum(retas[k])) / 4
            novo = cordao(k, finas[k], meio) or cordao(outro, finas[outro], -meio)
            for op in opcoes:
                op += novo
    saida = [Grupo(cs, da_chapa) for op in opcoes if (cs := [c for c in op if c.comprimento > MENOR])]
    if not saida:
        raise SemConta(SEM_CANTO)
    for g in saida:
        g.aviso = "trechos sem canto para o filete, fora da conta" if sem_canto and lados == ps.CONTORNO else ""
    return saida


# --- a resistência ------------------------------------------------------------------------------------------------------
def fator_do_comprido(comprimento: float, perna: float) -> float:
    """6.2.6.2.3: β = 1,2 − 0,002·lw/dw, entre 0,6 e 1, do filete com mais de 100 pernas em emenda por sobreposição."""
    return min(1.0, max(0.6, 1.2 - 0.002 * comprimento / perna))


def verificar(g: Grupo, tipo: str, perna: float, eletrodo: str, acos: tuple[Aco, Aco], F: np.ndarray, M: np.ndarray) -> tuple[list[lig.Conferencia], int]:
    """As conferências de todas as combinações, da pior para a melhor, e o índice da combinação da pior. `F` e `M` (n × 3) no centro do grupo."""
    feitas = com_as_combinacoes(g, tipo, perna, eletrodo, acos, F, M)
    return [c for c, _i in feitas], feitas[0][1] if feitas else 0


def com_as_combinacoes(g: Grupo, tipo: str, perna: float, eletrodo: str, acos: tuple[Aco, Aco], F: np.ndarray, M: np.ndarray) -> list[tuple[lig.Conferencia, int]]:
    """As de `verificar`, cada uma com o índice da combinação que a governa."""
    filete = tipo == ps.FILETE
    if tipo == ps.PARCIAL:
        raise SemConta("penetração parcial sem a garganta efetiva")
    if filete and max(c.fresta for c in g.cordoes) > FRESTA_MAXIMA:
        raise SemConta("a fresta na raiz passa de 5 mm: chanfre a borda na inclinação da mesa")
    gargantas = [c.garganta(perna) if filete else c.parede for c in g.cordoes]             # mm
    if min(gargantas) <= 0.0:
        raise SemConta("a fresta na raiz passa da perna do filete")
    f = g.forcas(np.atleast_2d(F), np.atleast_2d(M), min(gargantas) / 1000)
    n = np.repeat([c.normal for c in g.cordoes], 2, axis=0)
    modulo = np.linalg.norm(f, axis=2)
    fora = np.abs(np.einsum("ijk,jk->ij", f, n))
    no_plano = np.sqrt(np.maximum(modulo ** 2 - fora ** 2, 0.0))
    achadas = []

    def pior(sd: np.ndarray, rd: np.ndarray, titulo: str, item: str, passos) -> None:
        u = sd / rd[None]
        i, j = np.unravel_index(int(u.argmax()), u.shape)
        achadas.append((float(u[i, j]), int(i), lig.Conferencia(titulo, item, float(sd[i, j]), float(rd[j]), "kN/m", passos=tuple(passos(j // 2)))))
    if filete:
        fw = lig.fw_do_eletrodo(eletrodo)
        beta = [fator_do_comprido(1000 * c.comprimento, perna) if c.sobreposta else 1.0 for c in g.cordoes]
        pior(modulo, np.repeat([0.6 * fw * a * b / lig.GAMA_W2 for a, b in zip(gargantas, beta)], 2), "Metal da solda", "6.2.5", lambda k: (
            Passo("perna", perna, "mm"), Passo("a", gargantas[k], "mm"), Passo("L", 1000 * g.comprimento, "mm"), Passo("fw", fw, "MPa"),
            Passo("β", beta[k]), Passo("γw2", lig.GAMA_W2)))
    fraco = min(acos, key=lambda a: min(a.fy / GAMA_A1, a.fu / GAMA_A2))
    if g.da_chapa:
        k = min(fraco.fy / GAMA_A1, fraco.fu / GAMA_A2)
        pior(np.sqrt(fora ** 2 + (no_plano / 0.6) ** 2), np.repeat([k * c.parede for c in g.cordoes], 2), "Chapa junto da solda", "6.5",
             lambda j: (Passo("t", g.cordoes[j].parede, "mm"), Passo("fy", fraco.fy, "MPa"), Passo("fu", fraco.fu, "MPa")))
    for lado, a in enumerate(acos):
        t = np.repeat([c.fundos[lado] or math.inf for c in g.cordoes], 2)
        if np.isfinite(t).any():
            k = 0.6 * min(a.fy / GAMA_A1, a.fu / GAMA_A2)
            rd = np.where(np.isfinite(t), k * np.where(np.isfinite(t), t, 0.0), 1e12)
            pior(modulo, rd, "Peça atrás da solda, ao corte", "6.5.5", lambda j, lado=lado, a=a: (
                Passo("t", g.cordoes[j].fundos[lado], "mm"), Passo("fy", a.fy, "MPa"), Passo("fu", a.fu, "MPa")))
    achadas.sort(key=lambda x: -x[0])
    return [(c, i) for _u, i, c in achadas]


def resistencia_do_metal_da_solda(g: Grupo, perna: float, eletrodo: str) -> float:
    """kN do filete com a força no centro do grupo, para quem não tem o esforço."""
    return 0.6 * lig.fw_do_eletrodo(eletrodo) * sum(max(c.garganta(perna), 0.0) * c.comprimento for c in g.cordoes) / lig.GAMA_W2
