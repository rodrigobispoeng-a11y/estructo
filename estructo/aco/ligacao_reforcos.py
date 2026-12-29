"""MET.38e: as chapas a mais da placa de base e da chapa simples no cálculo: nervuras e travessas na base; chapa de mesa a mesa, enrijecedor atrás da alma e
travas na chapa simples (D-4320). Sem Qt.

São peças e cordões como os outros de `ligacao_mef`: a força que cada uma leva sai da análise. Os contornos e as medidas de partida daqui servem também às macros do
3D (`geometria/ligacoes_reforcos.py`), para o desenhado e o calculado serem a mesma chapa. Medidas em mm, geometria do modelo em m."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lig
from estructo.aco.ligacao_mef import Ligacao, LigacaoInvalida, Peca, Solda
from estructo.aco.ponta_inclinada import FILETE_DE, FOLGA
from estructo.aco.secoes import SecaoAco

X, Y, Z = np.eye(3)
NAS_MESAS, NA_ALMA, NAS_DUAS, TRAVESSAS = "mesas", "alma", "duas", "travessas"
NERVURAS = {"": "Sem nervuras", NAS_MESAS: "Nas mesas do pilar", NA_ALMA: "Na alma do pilar", NAS_DUAS: "Nas mesas e na alma", TRAVESSAS: "Travessas nas pontas das mesas"}
NERVURA, TRAVESSA, ATRAS, TRAVA = "Nervura da base", "Travessa da base", "Enrijecedor atrás da alma", "Trava"
CHAPA = "Chapa simples"
BORDA_LIVRE = 0.56               # NBR 8800, Tabela F.1: b/t da chapa com uma borda livre até b/t = 0,56 √(E/fy)
RECUO = 10.0                     # da nervura à borda da placa de base, para o cordão
CHANFRO = 20.0                   # no canto da nervura, para a solda do perfil passar
LARGURA_MINIMA = 2 * CHANFRO + 5.0
RAIZ2 = math.sqrt(2)


@dataclass
class Reforcos:
    """`t_nervura` e `h_nervura` valem também para as travessas. `atras` e `travas` são espessuras, 0 = sem."""
    nervuras: str = ""
    h_nervura: float = 200.0
    t_nervura: float = 9.5
    mesa_a_mesa: bool = False
    atras: float = 0.0
    travas: float = 0.0
    solda: float = 5.0 / RAIZ2                              # garganta dos cordões destas chapas; a de mesa a mesa leva o da chapa simples

    def __bool__(self) -> bool:
        return bool(self.nervuras or self.mesa_a_mesa or self.atras > 0 or self.travas > 0)


def de(p) -> Reforcos:
    return p.reforcos or Reforcos()


# --- medidas e contornos, também das macros ------------------------------------------------------------------------------
def acima(x: float, passo: float = 10.0) -> float:
    return passo * math.ceil(x / passo - 1e-9)


def comercial(t: float) -> float:
    return next((c for c in lt.CHAPAS_COMERCIAIS if c >= t - 0.4), lt.CHAPAS_COMERCIAIS[-1])


def espessura_compacta(b: float, minima: float) -> float:
    """A espessura que deixa a chapa de largura livre `b` compacta em aço de 250 MPa."""
    return comercial(max(minima, b / (BORDA_LIVRE * math.sqrt(200000.0 / 250.0))))


def altura_da_nervura(larga: float) -> float:
    return acima(max(150.0, 1.5 * larga))


def comprimento_da_travessa(comprimento: float, desvio: float = 0.0) -> float:
    """`comprimento` da placa e `desvio` do pilar nela, na direção da alma."""
    return math.floor((comprimento / 2 - abs(desvio) - RECUO) * 2)


def altura_da_travessa(longa: float, h: float) -> float:
    return acima(max(200.0, 1.5 * (longa - h) / 2))


def ponta(alta: float) -> float:
    return min(50.0, alta / 3)


def nervura(longa: float, alta: float) -> list[tuple[float, float]]:
    """Trapézio: a placa embaixo, o perfil à esquerda, o canto dos dois chanfrado."""
    cima = min(25.0, longa / 2)
    return [(CHANFRO, 0.0), (longa, 0.0), (longa, ponta(alta)), (cima, alta), (0.0, alta), (0.0, CHANFRO)]


def travessa(longa: float, alta: float, h: float) -> list[tuple[float, float]]:
    """Da altura toda na largura `h` do perfil, com `CHANFRO` a mais para o cordão de fora das mesas, e em rampa até as pontas."""
    m, h, baixa = longa / 2, h / 2 + CHANFRO, ponta(alta)
    return [(-m, 0.0), (m, 0.0), (m, baixa), (h, alta), (-h, alta), (-m, baixa)]


def mesa_a_mesa(b0: float, b1: float, d0: float, d1: float, aba: float, largura: float, c: float) -> list[tuple[float, float]]:
    """Da face da alma, de `b0` a `b1` até a ponta `aba` das mesas e, daí à `largura`, de `d0` a `d1`. `c`: o chanfro nos cantos da alma."""
    pontos = [(0.0, b0 + c), (c, b0), (aba, b0), (aba, d0), (largura, d0), (largura, d1), (aba, d1), (aba, b1), (c, b1), (0.0, b1 - c)]
    return [q for k, q in enumerate(pontos) if math.dist(q, pontos[k - 1]) > 0.5]


def canto_da_alma(tf: float, raio: float) -> float:
    """O chanfro que passa do raio de concordância com folga, das chapas entre as mesas da viga."""
    return acima(tf + raio, 5.0)


def canto_do_enrijecedor(minimo: float, larga: float, longa: float) -> float:
    """O chanfro da trava e do enrijecedor atrás da alma, de `larga` × `longa`: o usual dos enrijecedores ou o `minimo`, sem passar do que deixa 20 mm de cordão."""
    cabe = 5.0 * math.floor(min(larga - 20.0, longa / 2 - 20.0) / 5 + 1e-6)
    return max(min(max(lt.CHANFRO, minimo), cabe), 0.0)


# --- a placa de base -----------------------------------------------------------------------------------------------------
def _pe(p) -> tuple[float, float, float]:
    """mm: a altura do pilar, a largura das mesas e o que a placa passa da mesa, tirado o recuo."""
    s = p.pilar.secao
    if s.mesas and abs(s.mesas[0][0] - s.mesas[1][0]) > 1e-6 and de(p).nervuras == TRAVESSAS:
        raise LigacaoInvalida("as travessas pedem pilar com as duas mesas da mesma largura")
    return 1000 * s.h, 1000 * max(b for b, _ in lt._mesas(s)), math.floor(p.placa_x / 2 - 500 * s.h - RECUO + 1e-6)  # noqa: SLF001


def _nas_faces(p) -> list[tuple[str, str, float, float, np.ndarray]]:
    """(nome, peça do pilar, mm do eixo à face, mm da nervura, para onde ela vai) de cada nervura."""
    q, s, (_h, _b, nas_mesas) = de(p), p.pilar.secao, _pe(p)
    na_alma, r = math.floor(p.placa_y / 2 - 500 * s.tw - RECUO + 1e-6), []
    if q.nervuras in (NAS_MESAS, NAS_DUAS):
        r += [(f"{NERVURA}, {m}", f"{p.pilar.nome} {m}", 500 * s.h, nas_mesas, k * X) for m, k in zip(lt.MESAS_NA_BASE, (1, -1))]
    if q.nervuras in (NA_ALMA, NAS_DUAS):
        r += [(f"{NERVURA}, alma, {txt}", f"{p.pilar.nome} alma", 500 * s.tw, na_alma, k * Y) for txt, k in (("de um lado", 1), ("do outro", -1))]
    return r


def sugerir_na_base(p, nervuras: str) -> None:
    """As medidas de partida; com as travessas, a placa se alarga e os chumbadores passam para fora delas."""
    from estructo.aco import base_pilar as bp
    q = p.reforcos = Reforcos(nervuras)
    s = p.pilar.secao
    if nervuras == TRAVESSAS:
        h, a1, antes = _pe(p)[0], bp.TABELA_18[p.furos.d].a1, p.placa_y
        q.t_nervura = comercial(max(12.5, 0.6 * p.t_chapa))
        p.placa_y = 2 * max(fora_da_travessa(p, bp.TABELA_18[p.furos.d].lado_arruela) + a1, antes / 2)
        p.furos.posicoes = [(x, math.copysign(p.placa_y / 2 - a1, v)) for x, v in p.furos.posicoes]
        p.bloco_y = max(p.bloco_y, 50.0 * math.ceil((p.bloco_y + p.placa_y - antes) / 50))
        q.h_nervura = altura_da_travessa(comprimento_da_travessa(p.placa_x), h)
    else:
        larga = max(x[3] for x in _nas_faces(p))
        q.t_nervura, q.h_nervura = espessura_compacta(larga, 9.5), altura_da_nervura(larga)
    q.solda = _perna(q.t_nervura, p.t_chapa, 1000 * s.tw if nervuras in (NA_ALMA, NAS_DUAS) else 1000 * s.tf) / RAIZ2


def _perna(*t: float) -> float:
    """A usual para a mais fina das chapas, e nunca menos que a mínima da norma."""
    return max(5.0, lig.perna_minima(min(t)), round(0.7 * min(min(t), 12.5)))


def fora_da_travessa(p, arruela: float) -> float:
    """Do eixo do pilar ao chumbador de `arruela` que passa por fora das travessas, com lugar para a solda delas; 0 sem travessas."""
    return acima(_pe(p)[1] / 2 + de(p).t_nervura + arruela / 2 + 15.0, 5.0) if de(p).nervuras == TRAVESSAS else 0.0


def altura_na_base(p) -> float:
    """m, até onde o pilar tem de ir acima da placa para a força chegar às nervuras espalhada."""
    return de(p).h_nervura / 1000 + 0.75 * p.pilar.secao.h if de(p).nervuras else 0.0


def na_base(p, g: Ligacao, placa: str) -> None:
    """As nervuras ou travessas de `p.reforcos` no pé montado, com filetes dos dois lados no pilar e na placa."""
    q = de(p)
    if not q.nervuras:
        return
    if q.nervuras not in NERVURAS:
        raise LigacaoInvalida(f"nervuras desconhecidas: {q.nervuras}")
    if p.pilar.cone:
        raise LigacaoInvalida("as nervuras da base ainda não aceitam pilar de altura variável")
    if p.pilar.secao.forma != "I":
        raise LigacaoInvalida("as nervuras e as travessas da base só valem com pilar I ou H")
    if p.contra is not None:
        raise LigacaoInvalida("as nervuras ficariam no lugar da chapa de nó do contraventamento: use uma ou outra")
    if q.h_nervura < 2 * CHANFRO + 10:
        raise LigacaoInvalida("a nervura da base é baixa demais para a solda no pilar")
    base, t = p.t_chapa / 1000 * Z, q.t_nervura / 1000
    if q.nervuras == TRAVESSAS:
        _travessas(p, g, placa, base, t)
        return
    for nome, peca, face, longa, fora in _nas_faces(p):
        if longa < LARGURA_MINIMA:
            raise LigacaoInvalida("a placa quase não passa do pilar, e as nervuras não cabem: aumente a placa")
        em = lambda u, z, f=face, e=fora: base + (f + u) / 1000 * e + z / 1000 * Z  # noqa: E731
        lado = np.cross(Z, fora)
        g.pecas.append(Peca(nome, [np.array([em(*c) for c in nervura(longa, q.h_nervura)])], t, p.aco_chapa))
        for k, txt in ((1, "esquerda"), (-1, "direita")):
            g.soldas += [Solda(f"{nome}, no pilar, {txt}", nome, peca, em(0.0, CHANFRO), em(0.0, q.h_nervura), k * lado, q.solda, p.fw),
                         Solda(f"{nome}, na placa, {txt}", nome, placa, em(CHANFRO, 0.0), em(longa, 0.0), k * lado, q.solda, p.fw)]


def _travessas(p, g: Ligacao, placa: str, base: np.ndarray, t: float) -> None:
    q, s, (h, b, _) = de(p), p.pilar.secao, _pe(p)
    longa = comprimento_da_travessa(p.placa_x)
    if longa < h + 2 * CHANFRO:
        raise LigacaoInvalida("a placa quase não passa do pilar, e as travessas não cabem: aumente a placa")
    if b / 2 + q.t_nervura + RECUO > p.placa_y / 2 + 0.5:
        raise LigacaoInvalida("a placa é estreita para as travessas: aumente-a na direção das mesas")
    for k, txt in ((1, "de um lado"), (-1, "do outro")):
        nome, meio = f"{TRAVESSA}, {txt}", base + k * (b / 1000 + t) / 2 * Y
        g.pecas.append(Peca(nome, [np.array([meio + x / 1000 * X + z / 1000 * Z for x, z in travessa(longa, q.h_nervura, h)])], t, p.aco_chapa))
        for mesa, sx, tf in zip(lt.MESAS_NA_BASE, (1, -1), (m[1] for m in lt._mesas(s))):  # noqa: SLF001
            pe = base + sx * (s.h - tf) / 2 * X + k * b / 2000 * Y
            g.soldas += [Solda(f"{nome}, na {mesa}, {onde}", f"{p.pilar.nome} {mesa}", nome, pe, pe + q.h_nervura / 1000 * Z, sx * f * X, q.solda, p.fw)
                         for f, onde in ((1, "por fora"), (-1, "por dentro"))]
        for f, onde in ((1, "por fora"), (-1, "por dentro")):
            g.soldas.append(Solda(f"{nome}, na placa, {onde}", nome, placa, meio - longa / 2000 * X, meio + longa / 2000 * X, k * f * Y, q.solda, p.fw))


def dar_lugar_ao_no(p, g: Ligacao, placa: str) -> None:
    """MET.20zb: como no 3D (D-4500), a nervura no lugar de uma chapa de nó de `p.nos` sai, e a travessa ganha o rasgo e se solda nela."""
    from estructo.geometria import ligacoes_reforcos as no_3d
    if not de(p).nervuras or not p.nos:
        return
    for peca in [q for q in g.pecas if q.nome.startswith((NERVURA, TRAVESSA))]:
        r, cortes = _como_chapa(peca), []
        for no in p.nos:
            corte, em_cima = no_3d.onde_ocupa(r, _como_chapa(g.inteiras[no.nome]))
            if corte is not None and em_cima and peca.nome.startswith(TRAVESSA):
                raise LigacaoInvalida(f"a chapa de nó «{no.nome}» corre em cima da travessa da placa de base: diminua o deslocamento dela")
            if corte is not None:
                cortes.append((no, corte))
        if not cortes:
            continue
        antes = [s for s in g.soldas if peca.nome in (s.de, s.na)]
        g.pecas = [q for q in g.pecas if q is not peca]
        g.soldas = [s for s in g.soldas if peca.nome not in (s.de, s.na)]
        if peca.nome.startswith(TRAVESSA):
            _rasgar(p, g, placa, peca, r, cortes, antes)


def nota_do_no(p, g: Ligacao) -> str:
    """O que mudou nas nervuras da base por causa da chapa de nó, para as notas da calculadora e do memorial."""
    q = de(p)
    if p.tipo != lt.BASE or not q.nervuras or not p.nos:
        return ""
    if q.nervuras == TRAVESSAS:
        nas_chapas = {n.nome for n in p.nos for s in g.soldas if s.de.startswith(TRAVESSA) and s.na.startswith(n.nome)}
        quais = "a chapa de nó" if len(p.nos) == 1 else " e ".join(f"«{n}»" for n in sorted(g.sem_filete))
        diz = [f"Travessas (D-4501): entre a travessa e {quais}, o ângulo é de menos de 60°, e aí o filete não vale. Esses cordões do rasgo ficam fora da conta. Na obra, use penetração total neles."] * bool(g.sem_filete)
        diz += ["Travessas (D-4501): a que a chapa de nó cruza tem o rasgo do modelo e se solda nela com filete dos dois lados. Com a chapa de nó inclinada em planta, só conta o cordão do lado em que a borda do rasgo encosta nela."] * bool(nas_chapas)
        return " ".join(diz)
    saem = len(_nas_faces(p)) - sum(x.nome.startswith(NERVURA) for x in g.pecas)
    return f"Nervuras (D-4501): {'a que ficaria' if saem == 1 else 'as que ficariam'} no lugar da chapa de nó não {'entra' if saem == 1 else 'entram'} na conta, como no modelo." if saem else ""


def _como_chapa(q: Peca):
    """A chapa a prumo como as do modelo, para as mesmas contas de geometria do 3D."""
    from estructo.modelo.pecas_soldadas import ChapaMetalica
    pol, u = q.poligonos[0], np.cross(Z, q.normal)
    u = u / np.linalg.norm(u)
    return ChapaMetalica(q.nome, origem=tuple(pol[0]), u=tuple(u), v=tuple(Z), contorno=[(float((x - pol[0]) @ u), float((x - pol[0]) @ Z)) for x in pol], espessura=1000 * q.t)


def _rasgar(p, g: Ligacao, placa: str, peca: Peca, r, cortes: list, antes: list[Solda]) -> None:
    """As partes da travessa, cada uma com os cordões de antes no trecho em que ela continua, mais os do rasgo na chapa de nó, dos dois lados."""
    from shapely.geometry import Polygon

    from estructo.geometria import ligacoes_reforcos as no_3d
    o, u, q = np.array(r.origem), np.array(r.u), de(p)
    n = np.cross(u, Z)
    em = lambda a, z: o + a * u + z * Z  # noqa: E731
    no_plano = lambda x: (float((x - o) @ u), float((x - o) @ Z))  # noqa: E731
    partes = [Polygon(r.contorno)]
    for _no, corte in cortes:
        partes = [x for parte in partes for x in (no_3d.partes_da_travessa(parte, corte) if parte.intersection(corte).area > 1e-6 else [parte])]
    partes.sort(key=lambda x: x.bounds[0])
    abertas = [(no, corte) for no, corte in cortes if not filete_vale(u, g.inteiras[no.nome].normal)]
    g.sem_filete |= {no.nome for no, _corte in abertas}
    sem_filete = {q.nome for no, _corte in abertas for q in _da_chapa_de_no(g, no)}
    feitas, presas = 0, set()
    for parte in partes:
        nome = peca.nome if len(partes) == 1 else f"{peca.nome}, parte {feitas + 1}"
        soldas, no_pilar = [], False
        for s in antes:
            na_mesa = s.na == peca.nome
            margem = g.peca(s.de).t / 2 + s.garganta / 1000 if na_mesa else 0.0
            fora = float((np.asarray(s.a, float) - o) @ n) * n                    # o cordão da mesa fica na face da travessa
            for k, (a, b) in enumerate(_trechos(parte, no_plano(np.asarray(s.a, float)), no_plano(np.asarray(s.b, float)), margem)):
                no_pilar |= na_mesa
                soldas.append(replace(s, a=em(*a) + fora, b=em(*b) + fora, **({"na": nome} if na_mesa else {"de": nome}), nome=s.nome.replace(peca.nome, nome) + (f", trecho {k + 1}" if k else "")))
        nas_chapas = [w for no, corte in cortes for w in _no_rasgo(g, no, corte, parte, nome, em, n, q.solda, p.fw, peca.t)]
        if not no_pilar and not nas_chapas and not any(parte.distance(corte) < 1e-6 for _no, corte in abertas):
            continue                                         # só tocaria a placa de base: no 3D também não se cria
        feitas += 1
        pontos = [(round(a, 7), round(z, 7)) for a, z in parte.exterior.coords[:-1]]
        g.pecas.append(Peca(nome, [np.array([em(*x) for x in pontos])], peca.t, peca.aco))
        presas |= {s.na for s in nas_chapas}
        g.soldas += soldas + [s for s in nas_chapas if s.na not in sem_filete]
    for no, _corte in cortes:
        if no.nome not in g.sem_filete and not presas.intersection(q.nome for q in _da_chapa_de_no(g, no)):
            raise LigacaoInvalida(f"a travessa cruza a chapa de nó «{no.nome}» além de onde a força da barra entra: aumente «Do nó a cada barra» ou diminua a altura das travessas")


MENOR_CORDAO = 0.01              # m
MAIOR_FOLGA = 0.002              # m, da borda do rasgo à chapa de nó: a de 1,5 mm da chapa no esquadro, com o arredondamento (D-4501)


def filete_vale(u, normal) -> bool:
    """Se a chapa de nó, de normal `normal`, e a travessa, ao longo de `u`, se encontram entre 60° e 120°, a faixa do filete (D-3350): até 30° do esquadro em planta."""
    cosseno = abs(float(np.dot(u, normal))) / float(np.linalg.norm(u) * np.linalg.norm(normal))
    return 90.0 - math.degrees(math.acos(min(cosseno, 1.0))) >= FILETE_DE - FOLGA


def _trechos(parte, a, b, margem: float) -> list[tuple]:
    """Do segmento a–b, no plano da chapa, o que cabe em `parte` com `margem` para os dois lados."""
    from shapely.geometry import LineString
    a, b = np.array(a), np.array(b)
    comp = float(np.linalg.norm(b - a))
    d = (b - a) / comp
    lado, folgada = np.array([-d[1], d[0]]), parte.buffer(1e-6)
    return [(tuple(a + i * d), tuple(a + f * d)) for i, f in _comuns([_vaos(folgada.intersection(LineString([a + k * margem * lado, b + k * margem * lado])), a, d) for k in (0, 1, -1)])]


def _vaos(linhas, a: np.ndarray, d: np.ndarray) -> list[tuple[float, float]]:
    return [tuple(sorted(float((np.array(c[:2]) - a) @ d) for c in (x.coords[0], x.coords[-1]))) for x in getattr(linhas, "geoms", [linhas]) if x.geom_type == "LineString" and not x.is_empty]


def _comuns(listas: list[list[tuple[float, float]]]) -> list[tuple[float, float]]:
    """Os intervalos que estão em todas as listas, dos que dão um cordão."""
    saida = listas[0]
    for outra in listas[1:]:
        saida = [(max(a, c), min(b, e)) for a, b in saida for c, e in outra]
    return sorted((a, b) for a, b in saida if b - a > MENOR_CORDAO)


def _da_chapa_de_no(g: Ligacao, no) -> list[Peca]:
    return [q for q in g.pecas if q.nome == no.nome or q.nome.startswith(f"{no.nome}, ponta de ")]


def _no_rasgo(g: Ligacao, no, corte, parte, nome: str, em, n: np.ndarray, garganta: float, fw: float, t: float) -> list[Solda]:
    """Os filetes das bordas do rasgo na chapa de nó, onde ela está na análise, por fora e por dentro da travessa."""
    from shapely.geometry import LineString

    from estructo.aco.ligacao_mef import _regiao
    soldas, margem = [], t / 2 + garganta / 2000
    pontos = list(parte.exterior.coords)
    for u, lado in ((corte.bounds[0], "à esquerda"), (corte.bounds[2], "à direita")):
        borda = [sorted((a[1], b[1])) for a, b in zip(pontos, pontos[1:]) if max(abs(a[0] - u), abs(b[0] - u)) < 1e-6]
        for q in _da_chapa_de_no(g, no):
            r, e, o = _regiao(q)
            dentro = []
            for k in (0, 1, -1):
                a, b = (q.projetar(em(u, z) + k * margem * n) for z in (-1.0, 1.0))
                achado = r.intersection(LineString([(a - o) @ e[:2].T, (b - o) @ e[:2].T]))
                z0 = float(em(0.0, 0.0)[2])
                dentro.append([tuple(sorted(float(o[2] + np.array(c) @ e[:2, 2]) - z0 for c in (x.coords[0], x.coords[-1]))) for x in getattr(achado, "geoms", [achado]) if x.geom_type == "LineString" and not x.is_empty])
            # com a chapa de nó inclinada em planta, a borda no esquadro só encosta nela de um lado: o cordão do outro não conta
            longe = lambda f: np.linalg.norm((c := em(u, 0.0) + f * t / 2 * n) - q.projetar(c)) - q.t / 2  # noqa: E731
            numero = f" {no.nome.rpartition(' ')[2]}" if no.nome[-1].isdigit() else ""
            onde = f"na chapa de nó{numero}{q.nome.removeprefix(no.nome)}"
            for k, (a, b) in enumerate(_comuns([borda, *dentro])):
                soldas += [Solda(f"{nome}, {onde}, {lado}, {txt}" + (f", trecho {k + 1}" if k else ""), nome, q.nome, em(u, a), em(u, b), f * n, garganta, fw)
                           for f, txt in ((1, "por fora"), (-1, "por dentro")) if longe(f) < MAIOR_FOLGA]
    return soldas


# --- a chapa simples -----------------------------------------------------------------------------------------------------
def passa_das_mesas(p) -> bool:
    """Se a viga para antes das mesas do apoio e a chapa avança até ela."""
    return p.tipo == lt.CHAPA_SIMPLES and (p.apoio == lt.ALMA and not p.dentro or p.apoio == lt.VIGA and de(p).mesa_a_mesa)


def sugerir_na_simples(p, modelo: Reforcos) -> None:
    """As escolhas de `modelo` que servem ao apoio, com a espessura da chapa simples."""
    na_viga, trava = p.apoio == lt.VIGA, p.apoio == lt.ALMA and not p.dentro
    q = Reforcos(mesa_a_mesa=modelo.mesa_a_mesa and na_viga, atras=p.t_chapa if modelo.atras > 0 and na_viga else 0.0,
                 travas=p.t_chapa if modelo.travas > 0 and trava else 0.0, solda=_perna(p.t_chapa, 1000 * p.pilar.secao.tw) / RAIZ2)
    p.reforcos = q or None


def conferir(p) -> None:
    """O que cada chapa pede do apoio, antes de montar."""
    q = de(p)
    if not q:
        return
    if q.nervuras and p.tipo != lt.BASE:
        raise LigacaoInvalida("as nervuras e as travessas são da placa de base")
    if not (q.mesa_a_mesa or q.atras > 0 or q.travas > 0):
        return
    if p.tipo != lt.CHAPA_SIMPLES:
        raise LigacaoInvalida(f"a chapa de mesa a mesa, o enrijecedor atrás da alma e as travas são da «{lt.TIPOS[lt.CHAPA_SIMPLES]}»")
    if p.contra is not None:
        raise LigacaoInvalida("as chapas entre as mesas do apoio ficariam no lugar da chapa de nó do contraventamento: use uma ou outra")
    if q.mesa_a_mesa and p.apoio != lt.VIGA:
        raise LigacaoInvalida("a chapa de mesa a mesa é para a viga que chega à alma de outra viga")
    if q.mesa_a_mesa and (p.recorte_cima > 0 or p.recorte_baixo > 0):
        raise LigacaoInvalida("com a chapa de mesa a mesa a viga para antes das mesas do apoio, sem recorte: tire os recortes")
    if (q.mesa_a_mesa or q.atras > 0) and p.pilar.cone:
        raise LigacaoInvalida("as chapas entre as mesas pedem viga de apoio de altura constante")
    if q.atras > 0 and p.apoio != lt.VIGA:
        raise LigacaoInvalida("o enrijecedor atrás é para a alma da viga de apoio; no pilar, use as travas")
    if q.atras > 0 and p.outra is not None:
        raise LigacaoInvalida("com viga dos dois lados da alma não há lugar para o enrijecedor atrás dela: tire-o")
    if q.travas > 0 and (p.apoio != lt.ALMA or p.dentro):
        raise LigacaoInvalida("as travas são para a viga que chega à alma do pilar e para antes das mesas dele")


def entre_as_mesas(s: SecaoAco) -> tuple[float, float]:
    """m, do meio do perfil às faces de dentro das mesas, embaixo e em cima."""
    (_, ts), (_, ti) = lt._mesas(s)  # noqa: SLF001
    return -s.h / 2 + ti, s.h / 2 - ts


def chapa_simples(p, g: Ligacao, a: np.ndarray, normal: np.ndarray) -> tuple[Peca, list[Solda]]:
    """A chapa de mesa a mesa, com `a` no meio da altura dela, na face da alma, e os cordões na alma e nas duas mesas da viga de apoio."""
    s, h, z0 = p.pilar.secao, p.altura_chapa / 2, 1000 * float(a[2])
    meio = 1000 * lt._meio_do_apoio(p)  # noqa: SLF001
    b0, b1 = (meio + 1000 * v - z0 for v in entre_as_mesas(s))
    if -h < b0 - 0.5 or h > b1 + 0.5:
        raise LigacaoInvalida("a chapa que chega à viga passa das mesas do apoio: use a chapa simples comum")
    aba = 1000 * lt._aba(p)  # noqa: SLF001
    c = min(canto_da_alma(1000 * max(t for _, t in lt._mesas(s)), 1000 * s.raio), aba / 2)  # noqa: SLF001
    em = lambda x, z: a + x / 1000 * X + z / 1000 * Z  # noqa: E731
    peca = Peca(CHAPA, [np.array([em(*q) for q in mesa_a_mesa(b0, b1, -h, h, aba, p.largura_chapa, c)])], p.t_chapa / 1000, p.aco_chapa)
    soldas = []
    for k, txt in ((-1, "esquerda"), (1, "direita")):
        soldas += [Solda(f"{CHAPA}{onde}, {txt}", CHAPA, f"{p.pilar.nome} {na}", em(*i), em(*f), k * normal, p.solda_alma, p.fw) for onde, na, i, f in (
            ("", "alma", (0.0, b0 + c), (0.0, b1 - c)), (", mesa de cima", "mesa superior", (c, b1), (aba, b1)), (", mesa de baixo", "mesa inferior", (c, b0), (aba, b0)))]
    return peca, soldas


def na_simples(p, g: Ligacao, a: np.ndarray, normal: np.ndarray) -> None:
    """O enrijecedor atrás da alma e as travas; `a` é o meio da chapa simples na face da alma."""
    q, s, nome = de(p), p.pilar.secao, p.pilar.nome
    (b0, _), (b1, _) = lt._mesas(s)  # noqa: SLF001
    if q.atras > 0:
        meio, (baixo, cima) = lt._meio_do_apoio(p), entre_as_mesas(s)  # noqa: SLF001
        fundo = math.floor(500 * (min(b0, b1) - s.tw) + 1e-6) / 1000
        pe = lambda z: np.array([-s.tw / 2, a[1], meio + z])  # noqa: E731
        do_canto = replace(p, chanfro=canto_do_enrijecedor(canto_da_alma(1000 * max(t for _, t in lt._mesas(s)), 1000 * s.raio), 1000 * fundo, 1000 * (cima - baixo)), solda_alma=q.solda)  # noqa: SLF001
        chapa, soldas = lt._enrijecedor(do_canto, ATRAS, pe(baixo), pe(cima), -fundo * X, (  # noqa: SLF001
            (f"{nome} alma", "na alma"), (f"{nome} mesa superior", "na mesa de cima"), (f"{nome} mesa inferior", "na mesa de baixo")), Y, s, q.atras)
        g.pecas.append(chapa)
        g.soldas += soldas
    if q.travas > 0:
        fundo, (y0, y1), t = math.floor(1000 * lt._aba(p) + 1e-6) / 1000, entre_as_mesas(s), q.travas / 1000  # noqa: SLF001
        do_canto = replace(p, chanfro=canto_do_enrijecedor(acima(1000 * s.raio, 5.0), 1000 * fundo, 1000 * (y1 - y0)), solda_alma=q.solda)
        for k, txt in ((1, "de cima"), (-1, "de baixo")):
            borda = float(a[2]) + k * p.altura_chapa / 2000
            pe = lambda y, z=borda + k * t / 2: np.array([s.tw / 2, y, z])  # noqa: E731
            chapa, soldas = lt._enrijecedor(do_canto, f"{TRAVA} {txt}", pe(y0), pe(y1), fundo * X, (  # noqa: SLF001
                (f"{nome} alma", "na alma"), *((f"{nome} {m}", f"na {m}") for m in lt.MESAS_NA_BASE)), Z, s, q.travas)
            g.pecas.append(chapa)
            na_borda = np.array([s.tw / 2, a[1], borda])
            g.soldas += soldas + [Solda(f"{TRAVA} {txt}, na chapa simples, {lado}", CHAPA, f"{TRAVA} {txt}", na_borda, na_borda + fundo * X, f * normal, q.solda, p.fw)
                                  for f, lado in ((-1, "de um lado"), (1, "do outro"))]
