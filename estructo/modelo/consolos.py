"""Consolos lançados no modelo (P.12e1c, D-2831). Sem Qt.

O consolo pertence a uma família do edifício (as medidas) e fica hospedado num pilar ou numa viga da planta, a que
acompanha: no pilar, pela direção em relação ao ângulo dele e pelo afastamento do centro da seção; na viga, pela posição ao
longo do eixo e pelo lado. Medidas em m; `rebaixo` é a distância do nível da planta ao topo do concreto do consolo,
positiva para baixo (convenção do `dfs`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from estructo.geometria import poligonos as pg
from estructo.modelo.ids import novo_id

ESQUERDA, DIREITA = LADOS = ("Esquerda", "Direita")      # da viga, no sentido do primeiro ao último ponto
MEDIDAS = (("b", "largura"), ("comprimento", "comprimento"), ("h_ponta", "altura na ponta"))
TOL = 1e-6
PINO_ABAIXO_DO_NIVEL = 0.03          # m, do topo do pino ao nível da planta, onde fica o topo da viga (D-2972)
PINO_MINIMO = 0.10                   # m; se sobra menos, a viga apoiada não está abaixo do nível e o pino sai inteiro


@dataclass
class FamiliaConsolo:
    """As medidas comuns a vários consolos, como o catálogo de consolos do edifício: mudar a família muda todos."""
    nome: str = "CS1"
    id: str = field(default_factory=novo_id)
    b: float = 0.40                      # ao longo da face
    comprimento: float = 0.40            # da face à ponta
    h_ponta: float = 0.20
    h_misula: float = 0.20               # o que a altura cresce da ponta à face; 0 = reto
    # o pino do aparelho de apoio, no meio da largura (D-2972)
    pino: float = 0.02                   # diâmetro; 0 = sem pino
    pino_altura: float = 0.35            # acima do topo do consolo
    pino_face: float = 0.0               # da face do hospedeiro ao eixo do pino; 0 = no meio do apoio da viga

    @property
    def altura(self) -> float:
        """Na face do hospedeiro."""
        return self.h_ponta + self.h_misula

    @property
    def volume(self) -> float:
        return self.b * self.comprimento * (self.h_ponta + self.h_misula / 2)

    def do_pino(self, folga: float, rebaixo: float) -> tuple[float, float, float] | None:
        """(diâmetro, distância da face, altura acima do topo), D-2972; None sem pino. `folga`: entre a face e a ponta da viga;
        `rebaixo`: do nível da planta ao topo do consolo. O pino para a 3 cm do nível, para não sair por cima da viga."""
        if self.pino <= 0.0:
            return None
        cabe = rebaixo - PINO_ABAIXO_DO_NIVEL
        meio = math.floor((folga + self.comprimento) / 2 * 100 + 0.5 + TOL) / 100         # de centímetro em centímetro
        return (self.pino, self.pino_face or min(meio, self.comprimento - self.pino / 2),
                min(self.pino_altura, cabe) if cabe >= PINO_MINIMO else self.pino_altura)

    def titulo(self) -> str:
        """Largura × comprimento × altura na ponta / na face, em cm."""
        c = lambda v: f"{v * 100:.1f}".rstrip("0").rstrip(".").replace(".", ",")   # noqa: E731
        return f"{c(self.b)}×{c(self.comprimento)}×{c(self.h_ponta)}/{c(self.altura)}"


def sem_pino_padrao(dados: dict) -> dict:
    """Os dados da família (`asdict`) para assinatura, sem o pino como o programa o cria: o que foi gravado antes dele vale (D-2972)."""
    padrao = {k: getattr(FamiliaConsolo, k) for k in ("pino", "pino_altura", "pino_face")}
    return {k: v for k, v in dados.items() if k not in padrao or v != padrao[k]}


@dataclass
class Consolo:
    nome: str = "C1"
    id: str = field(default_factory=novo_id)
    familia_id: str = ""
    hospedeiro_id: str = ""
    rebaixo: float = 0.0
    direcao: float = 0.0                 # rad, no pilar: do eixo local x dele para onde o consolo sai
    afastamento: float = 0.0             # no pilar: do centro da seção ao eixo do consolo, para a esquerda da direção
    posicao: float = 0.0                 # na viga: ao longo do eixo lançado
    lado: str = ESQUERDA                 # na viga
    revisao: int = 0


@dataclass(frozen=True)
class Lugar:
    """O consolo em planta: o ponto do eixo na face do hospedeiro e a direção em que ele sai."""
    face: tuple[float, float]
    direcao: tuple[float, float]
    recuo: float = 0.0                   # face curva: quanto o concreto entra até encostar em toda a largura

    def ponto(self, s: float, t: float = 0.0) -> tuple[float, float]:
        (x, y), (ux, uy) = self.face, self.direcao
        return x + ux * s - uy * t, y + uy * s + ux * t

    def contorno(self, familia: FamiliaConsolo) -> tuple[tuple[float, float], ...]:
        m = familia.b / 2
        return (self.ponto(-self.recuo, -m), self.ponto(familia.comprimento, -m), self.ponto(familia.comprimento, m),
                self.ponto(-self.recuo, m))


def _sair(poligono, origem, u) -> float | None:
    """Distância, de `origem` na direção `u`, à última saída do polígono."""
    maior = None
    for a, b in zip(poligono, (*poligono[1:], poligono[0])):
        ex, ey = b[0] - a[0], b[1] - a[1]
        det = u[0] * ey - u[1] * ex
        if abs(det) < 1e-12:
            continue
        wx, wy = a[0] - origem[0], a[1] - origem[1]
        t, k = (wx * ey - wy * ex) / det, (wx * u[1] - wy * u[0]) / det
        if -1e-9 <= k <= 1.0 + 1e-9 and t > TOL and (maior is None or t > maior):
            maior = t
    return maior


def secao_do_pilar(edificio, pilar, pavimento_id: str):
    """Contorno em planta do lance que chega ao nível (o consolo fica abaixo dele); None se o pilar não toca a planta."""
    from estructo.geometria.solidos import contorno_do_pilar
    from estructo.modelo.elementos import lance_no_nivel
    lance = lance_no_nivel(edificio, pilar, pavimento_id, preferir="chega")
    try:
        return None if lance is None else contorno_do_pilar(pilar, lance)
    except (TypeError, ValueError):
        return None


def lugar(edificio, pavimento, consolo: Consolo) -> Lugar | None:
    """Onde o consolo está agora, pela posição do hospedeiro; None se ele não existe na planta ou a face não é alcançada."""
    familia = next((f for f in edificio.familias_consolo if f.id == consolo.familia_id), None)
    if familia is None:
        return None
    pilar = next((p for p in edificio.pilares if p.id == consolo.hospedeiro_id), None)
    if pilar is not None:
        secao = secao_do_pilar(edificio, pilar, pavimento.id)
        return _no_pilar(secao, pilar.angulo + consolo.direcao, consolo.afastamento, familia.b) if secao else None
    viga = next((v for v in pavimento.vigas if v.id == consolo.hospedeiro_id), None)
    return _na_viga(viga, consolo) if viga is not None else None


def _no_pilar(secao, angulo: float, afastamento: float, b: float) -> Lugar | None:
    u = (math.cos(angulo), math.sin(angulo))
    c = pg.centroide(secao)
    origem = (c[0] - u[1] * afastamento, c[1] + u[0] * afastamento)
    t = _sair(secao, origem, u)
    if t is None:
        return None
    m = b / 2 - 1e-6
    lados = [_sair(secao, (origem[0] - u[1] * k, origem[1] + u[0] * k), u) for k in (-m, m)]
    recuo = max([t - x for x in lados if x is not None] + [0.0])
    return Lugar((origem[0] + u[0] * t, origem[1] + u[1] * t), u, recuo if recuo > 1e-4 else 0.0)


def _na_viga(viga, consolo: Consolo) -> Lugar | None:
    from estructo.geometria.solidos import deslocamento_do_centroide
    from estructo.modelo.elementos import ponto_na_viga
    achado = ponto_na_viga(viga, consolo.posicao)
    if achado is None:
        return None
    (x, y), (ux, uy) = achado
    sinal = 1.0 if consolo.lado == ESQUERDA else -1.0
    d = deslocamento_do_centroide(viga.b, viga.alinhamento, viga.excentricidade) + sinal * viga.b / 2
    return Lugar((x - uy * d, y + ux * d), (-uy * sinal, ux * sinal))


def no_ponto(edificio, pavimento, ponto, alcance: float = 0.10, centrar: bool = True, dono: str = "",
             direcao: tuple[float, float] | None = None) -> dict[str, Any] | None:
    """Hospedeiro e posição (campos do `Consolo`) da face mais perto do ponto clicado; None sem face ao `alcance`. No pilar,
    o consolo fica no meio da face quando o clique cai no terço central dela (`centrar`). `dono`: só este pilar ou viga;
    `direcao`: só as faces que olham para esse lado."""
    melhor: tuple[float, dict] | None = None
    for pilar in edificio.pilares:
        secao = secao_do_pilar(edificio, pilar, pavimento.id) if dono in ("", pilar.id) else None
        if not secao:
            continue
        c = pg.centroide(secao)
        if len(secao) > 12:                             # circular: sai do centro para o clique
            d = math.dist(c, ponto)
            r = max(math.dist(c, q) for q in secao)
            ang = math.atan2(ponto[1] - c[1], ponto[0] - c[0])
            faces = [(abs(d - r) if d > r else 0.0, ang, 0.0)] if d > TOL else []
        else:
            anti = secao if pg.area_assinada(secao) > 0 else tuple(reversed(secao))
            faces = []
            for a, b in zip(anti, (*anti[1:], anti[0])):
                comp = math.dist(a, b)
                if comp <= TOL:
                    continue
                t = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
                n = (t[1], -t[0])                       # para fora
                s = min(max((ponto[0] - a[0]) * t[0] + (ponto[1] - a[1]) * t[1], 0.0), comp)
                dist = math.dist((a[0] + t[0] * s, a[1] + t[1] * s), ponto)
                s = comp / 2 if centrar and abs(s - comp / 2) <= comp / 6 else s
                q = (a[0] + t[0] * s, a[1] + t[1] * s)
                faces.append((dist, math.atan2(n[1], n[0]), -(q[0] - c[0]) * n[1] + (q[1] - c[1]) * n[0]))
        dentro = pg.ponto_no_poligono(tuple(ponto), secao) != pg.FORA
        if direcao is not None:
            faces = [f for f in faces if math.cos(f[1]) * direcao[0] + math.sin(f[1]) * direcao[1] >= math.cos(math.radians(46.0))]
        # só a face clicada (no canto, as duas): recusada, o consolo não passa para outra
        perto = min((f[0] for f in faces), default=math.inf)
        for dist, ang, afast in faces:
            if dist <= perto + 1e-3 and (dist <= alcance or dentro) and (melhor is None or dist < melhor[0]) \
                    and _alcanca(secao, ang, afast, dist, ponto):
                melhor = (dist, {"hospedeiro_id": pilar.id, "direcao": math.remainder(ang - pilar.angulo, math.tau),
                                 "afastamento": round(afast, 6)})
    if melhor is not None:
        return melhor[1]
    from estructo.geometria.solidos import deslocamento_do_centroide
    from estructo.modelo.elementos import ponto_na_viga, posicao_na_viga
    for viga in pavimento.vigas:
        if len(viga.pontos) < 2 or dono not in ("", viga.id):
            continue
        s = posicao_na_viga(viga, ponto)
        achado = ponto_na_viga(viga, s)
        if achado is None:
            continue
        (x, y), (ux, uy) = achado
        t = -(ponto[0] - x) * uy + (ponto[1] - y) * ux
        centro = deslocamento_do_centroide(viga.b, viga.alinhamento, viga.excentricidade)
        fora = max(abs(t - centro) - viga.b / 2, abs((ponto[0] - x) * ux + (ponto[1] - y) * uy))
        if fora <= alcance and (melhor is None or fora < melhor[0]):
            if direcao is not None:
                t = centro - direcao[0] * uy + direcao[1] * ux
            melhor = (fora, {"hospedeiro_id": viga.id, "posicao": round(s, 4), "lado": ESQUERDA if t >= centro else DIREITA})
    return melhor[1] if melhor else None


def _alcanca(secao, angulo: float, afastamento: float, dist: float, ponto) -> bool:
    """A face clicada é a que o consolo encontra, saindo do centro: no L e no U, a face de dentro pode ficar atrás (D-2831)."""
    onde = _no_pilar(secao, angulo, afastamento, 2e-3)
    u = (math.cos(angulo), math.sin(angulo))
    return onde is not None and abs((ponto[0] - onde.face[0]) * u[0] + (ponto[1] - onde.face[1]) * u[1]) <= dist + 1e-3


def largura_livre(edificio, pavimento, lugar_: dict[str, Any]) -> float:
    """m, o consolo mais largo que ainda encosta por inteiro no hospedeiro, neste lugar."""
    pilar = next((p for p in edificio.pilares if p.id == lugar_["hospedeiro_id"]), None)
    if pilar is None:
        return math.inf
    secao = secao_do_pilar(edificio, pilar, pavimento.id)
    ang = pilar.angulo + lugar_["direcao"]
    n = (-math.sin(ang), math.cos(ang))
    c = pg.centroide(secao)
    ts = [(q[0] - c[0]) * n[0] + (q[1] - c[1]) * n[1] for q in secao]
    a = lugar_["afastamento"]
    return 2.0 * min(max(ts) - a, a - min(ts))


def nome_livre(usados, prefixo: str) -> str:
    n = 1
    while f"{prefixo}{n}" in usados:
        n += 1
    return f"{prefixo}{n}"


def familias_em_uso(edificio) -> dict[str, int]:
    saida: dict[str, int] = {}
    for pav in edificio.pavimentos:
        for c in pav.consolos:
            saida[c.familia_id] = saida.get(c.familia_id, 0) + 1
    return saida


def malha(familia: FamiliaConsolo, onde: Lugar, topo: float) -> tuple[tuple, tuple, tuple]:
    """(vértices, triângulos, arestas) do consolo com o topo na cota dada: perfil trapezoidal vezes a largura."""
    m, c, r = familia.b / 2, familia.comprimento, onde.recuo
    perfil = [(-r, 0.0), (-r, -familia.altura), (0.0, -familia.altura), (c, -familia.h_ponta), (c, 0.0)]
    if r <= 0.0:
        del perfil[1]
        perfil[0] = (0.0, 0.0)
    n = len(perfil)
    vertices = tuple((*onde.ponto(s, t), topo + z) for t in (-m, m) for s, z in perfil)
    tris = [(0, k, k + 1) for k in range(1, n - 1)] + [(n, n + k + 1, n + k) for k in range(1, n - 1)]
    for k in range(n):
        j = (k + 1) % n
        tris += [(k, n + k, n + j), (k, n + j, j)]
    arestas = [(k, (k + 1) % n) for k in range(n)] + [(n + k, n + (k + 1) % n) for k in range(n)] + [
        (k, n + k) for k in range(n)]
    return vertices, tuple(tris), tuple(arestas)


# --- validação ----------------------------------------------------------------------------------------
def _numero(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validar_familia(f: FamiliaConsolo, base: str) -> list:
    from estructo.modelo import ERRO, Problema
    nome, p = f.nome or "Família de consolo", []
    if not isinstance(f.nome, str) or not f.nome.strip():
        p.append(Problema(ERRO, f"{base}.nome", "Família de consolo sem nome."))
    for campo, rotulo in MEDIDAS:
        v = getattr(f, campo)
        if not _numero(v) or v <= 0.0:
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: a medida «{rotulo}» deve ser positiva."))
    if not _numero(f.h_misula) or f.h_misula < 0.0:
        p.append(Problema(ERRO, f"{base}.h_misula", f"{nome}: a altura da mísula deve ser zero ou positiva."))
    return p or _validar_pino(f, base, nome)


def _validar_pino(f: FamiliaConsolo, base: str, nome: str) -> list:
    from estructo.modelo import ERRO, Problema
    if not _numero(f.pino) or f.pino < 0.0:
        return [Problema(ERRO, f"{base}.pino", f"{nome}: o diâmetro do pino deve ser zero ou positivo.")]
    if not _numero(f.pino_altura) or not _numero(f.pino_face) or f.pino_face < 0.0:
        return [Problema(ERRO, f"{base}.pino_face", f"{nome}: a altura e a posição do pino devem ser números positivos.")]
    if f.pino == 0.0:
        return []
    if f.pino_altura <= 0.0:
        return [Problema(ERRO, f"{base}.pino_altura", f"{nome}: a altura do pino deve ser positiva.")]
    r = f.pino / 2
    if f.pino > min(f.b, f.comprimento) or (f.pino_face and not r - TOL <= f.pino_face <= f.comprimento - r + TOL):
        return [Problema(ERRO, f"{base}.pino_face", f"{nome}: o pino não cabe no consolo.")]
    return []


def validar_familias(edificio, base: str) -> list:
    from estructo.modelo import ERRO, Problema
    p: list = []
    nomes = [f.nome for f in edificio.familias_consolo]
    for k, f in enumerate(edificio.familias_consolo):
        b = f"{base}.familias_consolo[{k}]"
        p += validar_familia(f, b)
        if f.nome and nomes.count(f.nome) > 1:
            p.append(Problema(ERRO, f"{b}.nome", f"Nome de família de consolo repetido ({f.nome})."))
    return p


def validar_consolo(edificio, pavimento, c: Consolo, base: str) -> list:
    from estructo.modelo import AVISO, ERRO, Problema
    nome, p = c.nome or "Consolo", []
    if not isinstance(c.nome, str) or not c.nome.strip():
        p.append(Problema(ERRO, f"{base}.nome", "Consolo sem nome."))
    for campo in ("rebaixo", "direcao", "afastamento", "posicao"):
        if not _numero(getattr(c, campo)):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: {campo} deve ser número."))
    if c.lado not in LADOS:
        p.append(Problema(ERRO, f"{base}.lado", f"{nome}: lado desconhecido ({c.lado})."))
    familia = next((f for f in edificio.familias_consolo if f.id == c.familia_id), None)
    if familia is None:
        p.append(Problema(ERRO, f"{base}.familia_id", f"{nome}: a família do consolo não existe."))
    pilar = next((q for q in edificio.pilares if q.id == c.hospedeiro_id), None)
    viga = None if pilar else next((v for v in pavimento.vigas if v.id == c.hospedeiro_id), None)
    if pilar is None and viga is None:
        p.append(Problema(ERRO, f"{base}.hospedeiro_id", f"{nome}: o pilar ou a viga do consolo não existe nesta planta.",
                          f"consolo-solto:{c.id}"))
    if p or validar_familia(familia, ""):
        return p
    onde = lugar(edificio, pavimento, c)
    if onde is None:
        dono = pilar or viga
        motivo = ("o consolo não encosta nele" if pilar is None or secao_do_pilar(edificio, pilar, pavimento.id)
                  else "ele não chega a esta planta")
        return [Problema(ERRO, f"{base}.hospedeiro_id", f"{nome}: fora do {dono.nome} ({pavimento.nome}): {motivo}.",
                         f"consolo-fora:{c.id}")]
    if viga is not None:
        from estructo.geometria.solidos import _desnivel_auxiliar
        topo = _desnivel_auxiliar(edificio, pavimento.id, viga) + float(viga.dfs)
        if c.rebaixo < topo - 1e-4 or c.rebaixo + familia.altura > topo + float(viga.h) + 1e-4:
            p.append(Problema(AVISO, f"{base}.rebaixo", f"{nome}: o consolo ({familia.altura * 100:.0f} cm na face) sai da "
                              f"altura da {viga.nome}.", f"consolo-altura:{c.id}"))
    elif _abaixo_da_base(edificio, pilar, pavimento, c.rebaixo + familia.altura):
        p.append(Problema(AVISO, f"{base}.rebaixo", f"{nome}: o consolo passa da base do {pilar.nome}, que nasce nesta planta.",
                          f"consolo-base:{c.id}"))
    elif _largura_da_face(secao_do_pilar(edificio, pilar, pavimento.id), onde, familia.b) is False:
        p.append(Problema(AVISO, f"{base}.afastamento", f"{nome}: a largura do consolo passa da face do {pilar.nome}.",
                          f"consolo-face:{c.id}"))
    return p


def _abaixo_da_base(edificio, pilar, pavimento, fundo: float) -> bool:
    from estructo.geometria.solidos import solidos_do_pilar
    if pilar.nasce_pavimento_id != pavimento.id:
        return False
    return pavimento.cota - fundo < min((s.z0 for s in solidos_do_pilar(edificio, pilar)), default=-math.inf) - 1e-4


def _largura_da_face(secao, onde: Lugar, b: float) -> bool:
    """O consolo encosta no pilar em toda a largura dele."""
    u, m = onde.direcao, b / 2 - 1e-4
    atras = 2.0 * max(math.dist(onde.face, q) for q in secao)
    return all(_sair(secao, onde.ponto(-atras, k), u) is not None for k in (-m, m))


# --- edição junto com o hospedeiro ----------------------------------------------------------------------
def hospedados(edificio, ids) -> list[tuple[str, Consolo]]:
    """(id da planta, consolo) dos consolos hospedados nos elementos dados."""
    ids = set(ids)
    return [(pav.id, c) for pav in edificio.pavimentos for c in pav.consolos if c.hospedeiro_id in ids]


def correr_na_face(edificio, pavimento_id: str, c: Consolo, dx: float, dy: float) -> None:
    """O consolo movido sem o hospedeiro corre na face dele: só vale a parte do deslocamento ao longo dela."""
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    onde = lugar(edificio, pav, c)
    if onde is None:
        return
    (ux, uy) = onde.direcao
    t = -dx * uy + dy * ux
    if any(p.id == c.hospedeiro_id for p in edificio.pilares):
        c.afastamento = round(c.afastamento + t, 6)
    else:                                  # na viga, a esquerda da direção do consolo é contra o eixo no lado esquerdo
        c.posicao = round(c.posicao + (-t if c.lado == ESQUERDA else t), 6)


def espelhar_junto(c: Consolo, antes, depois, angulo_eixo: float) -> None:
    """O consolo depois que o hospedeiro foi refletido (`antes` → `depois`) pela reta de ângulo `angulo_eixo`."""
    if hasattr(depois, "pontos"):          # viga: a ordem dos pontos se inverte, e o lado continua o mesmo
        c.posicao = round(pg.comprimento(antes.pontos) - c.posicao, 6)
        return
    c.direcao = math.remainder(2 * angulo_eixo - (antes.angulo + c.direcao) - depois.angulo, math.tau)
    c.afastamento = -c.afastamento
