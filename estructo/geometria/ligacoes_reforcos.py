"""As chapas a mais que o Advance Steel e o Tekla põem na placa de base e na chapa simples (MET.38d, pedido do Eng. Rodrigo de 27/12/2026): nervuras,
travessas e barra de cisalhamento na base; chapa de mesa a mesa, travas e enrijecedor atrás da alma na chapa simples.

Os contornos e as alturas de partida são os da calculadora «Ligação metálica» (`aco/ligacao_reforcos.py`, MET.38e), que dimensiona todas elas (D-4320).
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.aco import ligacao_reforcos as rf
from estructo.aco.ligacao_reforcos import BORDA_LIVRE, CHANFRO, RECUO
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf


def _comercial(t: float) -> float:
    from estructo.aco.fabricacao import CHAPAS_COMERCIAIS
    return next((c for c in CHAPAS_COMERCIAIS if c >= t - 0.4), CHAPAS_COMERCIAIS[-1])


def _esbelta(b: float, minima: float) -> float:
    """A espessura que deixa a chapa de largura livre `b` compacta em aço de 250 MPa."""
    return _comercial(max(minima, b / (BORDA_LIVRE * math.sqrt(200000.0 / 250.0))))


def _faixa(a, b, t: float):
    """O rastro da chapa em pé, de `a` a `b` na placa."""
    from shapely.geometry import LineString
    return LineString([a, b]).buffer(t / 2, cap_style="flat")


def alem_do_perfil(v: dict) -> tuple[float, float]:
    """mm, o que a placa automática passa do perfil, na largura e no comprimento, para as nervuras caberem com os chumbadores por fora."""
    return {lm.NAS_MESAS: (0.0, 130.0), lm.NA_ALMA: (130.0, 0.0), lm.NAS_DUAS: (130.0, 130.0),
            lm.TRAVESSAS: ((v["t_nervura"] or 12.5) + 110.0, 170.0)}.get(v["nervuras"], (0.0, 0.0))


# --- a placa de base ------------------------------------------------------------------------------------------------------
def na_base(ident: str, v: dict, f, q, pe, s: str, p, do_pe, largura: float, comprimento: float, furos, d: float):
    """As nervuras e a barra de cisalhamento de um pé. Devolve o que elas ocupam na placa, do centro dela, em mm, para os furos de graute desviarem."""
    from shapely.geometry import Point
    from shapely.ops import unary_union
    X, Y, Z = q.R[:, 1], q.R[:, 2], np.array([0.0, 0.0, 1.0])
    dx, dy, topo = v["desvio_x"], v["desvio_y"], v["graute"] + v["espessura"]
    ocupa, nome_da_chapa = [], f"CH{s}"

    def no_lugar(x, y, z) -> np.ndarray:                     # x e y do centro do pilar
        return pe + (x * X + y * Y + z * Z) / 1000.0

    def marcar(a, b, t: float, o_que: str) -> None:
        faixa = _faixa((a[0] - dx, a[1] - dy), (b[0] - dx, b[1] - dy), t)
        if any(faixa.distance(Point(x, y)) < 0.9 * d for x, y, _o in furos):
            raise lm.LigacaoInvalida(f"há chumbador em cima d{o_que}: mude o espaçamento ou a quantidade deles")
        ocupa.append(faixa)

    # (raiz na face do perfil, direção para fora, até onde a placa vai)
    raizes = []
    fechado = p.forma in pf.FECHADAS
    if v["nervuras"] in (lm.NA_ALMA, lm.NAS_DUAS):
        a, b = (-p.b / 2, p.b / 2) if fechado else gl._alma(q)  # noqa: SLF001
        raizes += [("A", (b, 0.0), X, (1.0, 0.0), largura / 2 + dx - b), ("B", (a, 0.0), -X, (-1.0, 0.0), largura / 2 - dx + a)]
    if v["nervuras"] in (lm.NAS_MESAS, lm.NAS_DUAS):
        eixo = 0.0 if p.forma in ("I", *pf.FECHADAS) else sum(gl._alma(q)) / 2  # noqa: SLF001 — no U, no plano da alma
        raizes += [("C", (eixo, p.h / 2), Y, (0.0, 1.0), comprimento / 2 + dy - p.h / 2), ("D", (eixo, -p.h / 2), -Y, (0.0, -1.0), comprimento / 2 - dy - p.h / 2)]
    if raizes:
        maior = max(r[-1] for r in raizes) - RECUO
        alta = v["h_nervura"] or rf.altura_da_nervura(maior)
        t = v["t_nervura"] or _esbelta(maior, 9.5)
        f.auto.update(h_nervura=rf.altura_da_nervura(maior), t_nervura=_esbelta(maior, 9.5))
        feitas = []
        for letra, (x, y), fora, (i, j), sobra in raizes:
            longa = math.floor(sobra - RECUO)
            if longa < rf.LARGURA_MINIMA:
                raise lm.LigacaoInvalida("a placa quase não passa do perfil, e as nervuras não cabem: aumente a placa")
            marcar((x, y), (x + i * longa, y + j * longa), t, "a nervura")
            f.chapa(f"NV{letra}{s}", no_lugar(x, y, topo), fora, Z, rf.nervura(longa, alta), t, v["aco"])
            feitas.append(f"NV{letra}{s}")
        _soldar(f, v, f"SN{s}", ident, feitas)
        _soldar(f, v, f"SP{s}", nome_da_chapa, feitas)
    if v["nervuras"] == lm.TRAVESSAS:
        if p.forma not in ("I", "RQ", "RR") and not fechado or p.forma == "TC":
            raise lm.LigacaoInvalida("as travessas pedem perfil I ou tubo de faces planas")
        longa = rf.comprimento_da_travessa(comprimento, dy)
        if longa < p.h + 2 * CHANFRO:
            raise lm.LigacaoInvalida("a placa quase não passa do perfil, e as travessas não cabem: aumente a placa")
        t = v["t_nervura"] or _comercial(12.5)
        alta = v["h_nervura"] or rf.altura_da_travessa(longa, p.h)
        f.auto.update(t_nervura=_comercial(12.5), h_nervura=rf.altura_da_travessa(longa, p.h))
        if p.b / 2 + t + RECUO > largura / 2 - abs(dx) + 0.5:
            raise lm.LigacaoInvalida("a placa é estreita para as travessas: aumente a largura")
        m, contorno = longa / 2, rf.travessa(longa, alta, p.h)
        feitas = []
        for letra, lado in (("A", 1), ("B", -1)):
            x = lado * (p.b + t) / 2
            marcar((x, -m), (x, m), t, "a travessa")
            f.chapa(f"TV{letra}{s}", no_lugar(x, 0.0, topo), Y, Z, contorno, t, v["aco"])
            feitas.append(f"TV{letra}{s}")
        _soldar(f, v, f"SN{s}", ident, feitas)
        _soldar(f, v, f"SP{s}", nome_da_chapa, feitas)
    if v["barra"] != lm.SEM_BARRA:
        larga = v["b_barra"] or gl._abaixo(max(80.0, 0.6 * p.b), 10.0)  # noqa: SLF001
        funda, t = v["h_barra"] or v["graute"] + 75.0, v["t_barra"] or 25.0
        f.auto.update(b_barra=gl._abaixo(max(80.0, 0.6 * p.b), 10.0), h_barra=v["graute"] + 75.0, t_barra=25.0)  # noqa: SLF001
        if funda < v["graute"] + 25.0:
            raise lm.LigacaoInvalida("a barra de cisalhamento quase não passa do graute: aumente a altura dela")
        feitas = [f"BC{s}"]
        marcar((-larga / 2, 0.0), (larga / 2, 0.0), t, "a barra de cisalhamento")
        f.chapa(f"BC{s}", no_lugar(0.0, 0.0, v["graute"]), X, -Z, gl._retangulo(-larga / 2, larga / 2, 0.0, funda), t, v["aco"])  # noqa: SLF001
        if v["barra"] == lm.EM_CRUZ:
            for letra, lado in (("A", 1), ("B", -1)):
                marcar((0.0, lado * t / 2), (0.0, lado * larga / 2), t, "a barra de cisalhamento")
                f.chapa(f"BC{letra}{s}", no_lugar(0.0, lado * t / 2, v["graute"]), lado * Y, -Z, gl._retangulo(0.0, (larga - t) / 2, 0.0, funda), t, v["aco"])  # noqa: SLF001
                feitas.append(f"BC{letra}{s}")
            _soldar(f, v, f"SC{s}", feitas[0], feitas[1:])
        # penetração total, como na Figura 24 da NBR 8800 e no cálculo
        f.soldar(f"SB{s}", nome_da_chapa, feitas, {**v, "solda": ps.TOTAL, "perna": None}, lados=ps.DOIS_LADOS)
    return unary_union(ocupa) if ocupa else None


def _soldar(f, v: dict, chave: str, principal: str, secundarias, lados: str = ps.DOIS_LADOS) -> None:
    """Filete dos dois lados de cada chapa, com a perna pedida ou, sem ela, a mínima."""
    f.soldar(chave, principal, secundarias, {**v, "solda": ps.FILETE, "perna": v["perna_reforco"]}, lados=lados)


# --- a chapa de nó no mesmo pé (D-4500) -----------------------------------------------------------------------------------
SOBRA_DA_TRAVESSA = 50.0         # mm, o menor pedaço dela em cima ou embaixo do rasgo


def dar_lugar_ao_no(edificio, x, f) -> None:
    """As nervuras e travessas da placa de base `x` que ficariam no lugar de uma chapa de nó do mesmo pilar: a nervura sai, porque as duas não cabem no mesmo plano, e
    a travessa ganha um rasgo e se solda na chapa de nó. Só a chapa de nó soldada na placa faz as vezes da nervura; sem essa solda, o aviso diz (MET.20ze)."""
    if x.tipo != lm.BASE or not (reforcos := [k for k in f.chapas if k[:2] in ("NV", "TV")]):
        return
    nos = {i: y.nome for y in edificio.ligacoes_metalicas if y.tipo == lm.NO and x.pecas[0] in y.pecas for k, i in y.criadas.items() if k[:2] == "CH"}
    na_placa = {i for y in edificio.ligacoes_metalicas if y.tipo == lm.NO and x.pecas[0] in y.pecas for k, i in y.criadas.items() if k[:2] == "CH" and f"SP{k[2:]}" in y.criadas}
    antes, divididas = len(f.avisos), {}
    chapas = [c for c in edificio.chapas_metalicas if c.id in nos] if nos else []
    for c in chapas:
        for chave in reforcos:
            for k in [k for k in f.chapas if k == chave or k.startswith(f"{chave}/")]:                # as partes de uma travessa já dividida
                r = f.chapas[k]
                corte, em_cima_dela = onde_ocupa(r, c)
                if corte is None:
                    continue
                if k[:2] == "NV":
                    _tirar(f, k)
                    soldada = next((q for q in chapas if q.id in na_placa and onde_ocupa(r, q)[0] is not None), None)               # com duas no lugar dela, vale a da placa
                    f.avisar(f"A nervura no lugar da chapa de nó {nos[(soldada or c).id]} não se cria: " + (
                        "a chapa de nó prende o pilar à placa no plano dela." if soldada else
                        "as duas ocupariam o mesmo lugar. A chapa de nó não se solda na placa de base, que fica sem reforço desse lado."))
                elif em_cima_dela:
                    f.avisar(f"A chapa de nó {nos[c.id]} corre em cima da travessa: diminua o deslocamento dela.")
                else:
                    dividiu, basta_subir = _rasgar_a_travessa(f, x, k, c, corte)
                    if dividiu:
                        divididas[chave] = divididas.get(chave, True) and basta_subir
    for chave, basta_subir in divididas.items():
        _so_as_que_encostam(edificio, f, chave)
        partes = sum(k == chave or k.startswith(f"{chave}/") for k in f.chapas)
        if partes > 1:
            f.avisar(f"A travessa vai em {({2: 'duas', 3: 'três'}).get(partes, partes)} partes, soldadas {'nas chapas' if partes > 2 else 'na chapa'} de nó"
                     + (": para ela passar inteira por cima, aumente a altura das nervuras." if basta_subir else "."))
    if nos and any(k[:2] == "TV" for k in f.chapas):
        _avisar_das_barras(edificio, f, {i for y in edificio.ligacoes_metalicas if y.tipo == lm.NO and x.pecas[0] in y.pecas for i, *_r in y.cortes})
    f.do_no += f.avisos[antes:]


def _onde_passa(r, c, sen: float):
    """O retângulo da chapa de nó `c` no plano do reforço `r`, com a folga, em m; None quando ela não chega lá."""
    from shapely.geometry import LineString, Polygon, box
    n, m = np.array(r.normal, float), np.array(c.normal, float)
    if abs(m[2]) > 1e-3 or not _se_cruzam(r, c):             # a chapa de nó do pé fica sempre a prumo
        return None
    meia = (c.espessura + r.espessura * abs(float(n @ m))) / 2000 / sen
    ao_longo = np.cross(m, (0.0, 0.0, 1.0))
    o, corre = np.array(r.origem, float), np.array(r.u, float)
    # a reta a prumo em que os dois planos do meio se cruzam, em volta da qual a chapa de nó ocupa a espessura do reforço
    u0 = float((np.array(c.origem) - o) @ m) / float(corre @ m)
    q = o + u0 * corre
    contorno = Polygon([((p := np.array(c.ponto(a, b)) - q) @ ao_longo, p[2]) for a, b in c.contorno])
    largo = (r.espessura + c.espessura * abs(float(n @ m))) / 2000 / sen
    dentro = contorno.intersection(box(-largo, -9.0, largo, 9.0))
    if dentro.is_empty or isinstance(dentro, LineString):
        return None
    folga = gl.RASGO / 1000
    return box(u0 - meia - folga / 2, dentro.bounds[1] - folga, u0 + meia + folga / 2, 0.005 * math.ceil((dentro.bounds[3] + folga) / 0.005 - 1e-6))


def _se_cruzam(r, c) -> bool:
    """Se as duas chapas a prumo ocupam o mesmo lugar: nas retas a prumo comuns às duas, tomadas em cinco planos da espessura de cada uma."""
    from shapely.geometry import LineString, Polygon
    minha, dela = Polygon(r.contorno), Polygon(c.contorno)

    def trecho(q, contorno, p):
        """(baixo, alto) das partes da reta a prumo que passa em `p` dentro da chapa."""
        o, u, v = (np.array(k, float) for k in (q.ponto(0.0, 0.0), q.u, q.v))
        a, z = (((p + (0.0, 0.0, h) - o) @ u, (p + (0.0, 0.0, h) - o) @ v) for h in (-9.0, 9.0))
        dentro = contorno.intersection(LineString([a, z]))
        cota = lambda k: float(o[2] + k[0] * u[2] + k[1] * v[2])  # noqa: E731
        return [sorted(map(cota, (g.coords[0], g.coords[-1]))) for g in getattr(dentro, "geoms", [dentro]) if g.geom_type == "LineString" and not g.is_empty]
    n, m, o, q = (np.array(k, float) for k in (r.normal, c.normal, r.origem, c.origem))
    planos = np.linalg.inv(np.array([n[:2], m[:2]]))
    for a in np.linspace(-0.49, 0.49, 5) * r.espessura / 1000:
        for b in np.linspace(-0.49, 0.49, 5) * c.espessura / 1000:
            p = np.array([*(planos @ (n[:2] @ o[:2] + a, m[:2] @ q[:2] + b)), 0.0])
            if any(min(x[1], y[1]) - max(x[0], y[0]) > 1e-4 for x in trecho(r, minha, p) for y in trecho(c, dela, p)):
                return True
    return False


def _avisar_das_barras(edificio, f, ids) -> None:
    """A barra não se recorta na travessa: quem projeta sobe a barra ou baixa a travessa."""
    from estructo.aco.nos_tipicos import _convexos_se_atravessam, _da_chapa, _do_perfil
    from estructo.geometria.pecas_de_aco import prismas
    barras = {b.id: b.nome for b in edificio.barras_metalicas}
    for ident in sorted(barras.keys() & ids, key=barras.get):
        if any(_convexos_se_atravessam(_da_chapa(f.chapas[k]), _do_perfil(q)) for q in prismas(edificio, {ident}) for k in f.chapas if k[:2] == "TV"):
            f.avisar(f"{barras[ident]} bate na travessa da placa de base: aumente «Do nó a cada barra» na chapa de nó ou diminua a altura das travessas.")


def _tirar(f, chave: str) -> None:
    fora = {chave, f.chapas.pop(chave).id}                   # nas soldas a peça é a chave ou, na ligação já acumulada, o id
    for k, s in list(f.soldas.items()):
        s.secundarias = [i for i in s.secundarias if i not in fora]
        if not s.secundarias:
            del f.soldas[k]


def _rasgar_a_travessa(f, x, chave: str, c, corte) -> tuple[bool, bool]:
    """Aberto embaixo quando a chapa de nó desce até a placa, e em cima quando ela passa alto. Onde sobraria pouco, a travessa vai em partes. Devolve se ela se
    dividiu e se, mais alta, ela passaria inteira."""
    from shapely.geometry import Polygon
    r = f.chapas[chave]
    inteira = Polygon(r.contorno)
    u0, _v0, u1, _v1 = corte.bounds
    partes = partes_da_travessa(inteira, corte)
    raiz, novas = chave.split("/")[0], []
    for k, q in enumerate(partes):
        pontos = [(round(a, 7), round(b, 7)) for a, b in q.exterior.coords[:-1]]
        nova = chave if k == 0 else next(n for i in range(2, 99) if (n := f"{raiz}/{i}") not in f.chapas)
        novas.append(nova)
        f.chapas[nova] = replace(r, nome=nova, contorno=pontos if q.exterior.is_ccw else pontos[::-1], **({} if k == 0 else {"id": ps.ChapaMetalica().id}))
    for s in f.soldas.values():
        if chave in s.secundarias or r.id in s.secundarias:
            s.secundarias = [*s.secundarias, *novas[1:]]
    n = next(k for k in range(1, 99) if f"SG{raiz[2:]}{k}" not in f.soldas)
    _soldar(f, lm.conferir(x.tipo, x.parametros), f"SG{raiz[2:]}{n}", c.id, novas, _lados_que_encostam(r, c, corte))
    # na rampa da ponta, a altura pouco muda com a da travessa
    no_alto = [u for u, v in r.contorno if v > inteira.bounds[3] - 1e-6]
    return len(partes) > 1, min(no_alto) <= u0 and u1 <= max(no_alto)


def _lados_que_encostam(r, c, corte) -> str:
    """Com a chapa de nó inclinada em planta, cada borda do rasgo só encosta nela numa face da travessa: a outra não leva cordão, como na conta (D-4501 e D-4502)."""
    o, n = np.array(c.origem, float), np.array(c.normal, float)
    longe = max(abs(float((np.array(r.ponto(u, 0.0, z)) - o) @ n)) for u in (corte.bounds[0], corte.bounds[2]) for z in r.faixa) - c.espessura / 2000
    return ps.DOIS_LADOS if longe < rf.MAIOR_FOLGA else ps.UM_LADO


def partes_da_travessa(inteira, corte) -> list:
    """O contorno `inteira` com o rasgo `corte`, em m, da esquerda para a direita: a mesma regra no 3D e no cálculo."""
    from shapely.geometry import box
    u0, v0, u1, v1 = corte.bounds
    alta, minimo = inteira.intersection(box(u0, -9.0, u1, 9.0)).bounds[3], SOBRA_DA_TRAVESSA / 1000
    em_cima, embaixo = alta - v1, v0
    de, ate = (-9.0, v1) if em_cima >= max(minimo, embaixo) else (v0, 9.0) if embaixo >= minimo else (-9.0, 9.0)
    partes = inteira.difference(box(u0, de, u1, ate))
    return sorted((q for q in getattr(partes, "geoms", [partes]) if q.area > 1e-4), key=lambda q: q.bounds[0])


def onde_ocupa(r, c):
    """O lugar da chapa de nó `c` no plano do reforço `r`, em m: um retângulo, ou o contorno dela quando as duas correm uma em cima da outra. None quando não se
    tocam. O segundo valor diz se são paralelas."""
    from shapely.geometry import Polygon
    o, u, n, m = (np.array(q, float) for q in (r.origem, r.u, r.normal, c.normal))
    sen = float(np.linalg.norm(np.cross(n, m)))
    if sen < 0.01:                                           # no mesmo plano
        if abs(float((np.array(c.origem) - o) @ n)) * 2000 > r.espessura + c.espessura - 0.1:
            return None, True
        corte = Polygon([((q := np.array(c.ponto(a, b)) - o) @ u, q @ np.array(r.v)) for a, b in c.contorno])
    else:
        corte = _onde_passa(r, c, sen)
    return (None if corte is None or Polygon(r.contorno).intersection(corte).area < 1e-6 else corte), sen < 0.01


def _so_as_que_encostam(edificio, f, raiz: str) -> None:
    """Das partes da travessa `raiz`, cada solda fica com as que tocam a peça principal dela. A que só tocaria a placa de base não se cria."""
    from estructo.geometria import pecas_de_aco as pa
    das_partes = {n: k for k, c in f.chapas.items() if k == raiz or k.startswith(f"{raiz}/") for n in (k, c.id)}
    chapas = {c.id: c for c in edificio.chapas_metalicas} | {n: c for k, c in f.chapas.items() for n in (k, c.id)}
    presas = set()
    for k, s in list(f.soldas.items()):
        if das_partes.keys().isdisjoint(s.secundarias):
            continue
        principal = [pa.da_chapa(chapas[s.principal])] if s.principal in chapas else pa.prismas(edificio, {s.principal})
        s.secundarias = [i for i in s.secundarias if i not in das_partes or pa.encostam(principal, [pa.da_chapa(chapas[i])])]
        if k[:2] != "SP":
            presas |= {das_partes[i] for i in s.secundarias if i in das_partes}
        if not s.secundarias:
            del f.soldas[k]
    for k in {*das_partes.values()} - presas:
        _tirar(f, k)
        f.avisar("A ponta da travessa que não encosta no pilar nem na chapa de nó não se cria.")


# --- a chapa simples ------------------------------------------------------------------------------------------------------
def altura_livre(e, w) -> tuple[float, float]:
    """mm, na viga de apoio: de uma mesa à outra, da altura do encontro."""
    z0, z1 = gl._extensao(e.w, e, e.Z)  # noqa: SLF001
    return z0 + w.tf, z1 - w.tf


def de_mesa_a_mesa(v: dict, e, w, aba: float, contorno: list, largura: float, meio: float, altura: float, desce: float) -> list:
    """O contorno da chapa que enche a viga de apoio até a ponta das mesas e segue até os parafusos."""
    if e.em_pe or not aba:
        raise lm.LigacaoInvalida("a chapa de mesa a mesa é para a viga que chega à alma de outra viga")
    if v["inclinada"] and e.segue or gl._queda(e)[0]:  # noqa: SLF001
        raise lm.LigacaoInvalida("a chapa de mesa a mesa pede a viga e o apoio de nível")
    baixo, cima = (z - desce for z in altura_livre(e, w))
    if meio + altura / 2 > cima + 0.5 or meio - altura / 2 < baixo - 0.5:
        raise lm.LigacaoInvalida("a viga que chega passa das mesas do apoio: use a chapa simples comum")
    return rf.mesa_a_mesa(baixo, cima, meio - altura / 2, meio + altura / 2, aba, largura, min(rf.canto_da_alma(w.tf, gl._raio(e.w.nome)), aba / 2))  # noqa: SLF001


def na_simples(obra, v: dict, f, e, w, apoio: str, s: str, aba: float, chapas: list, meio: float, altura: float, desce: float) -> None:
    """As travas entre as mesas do pilar, em cima e embaixo da chapa, e o enrijecedor do outro lado da alma."""
    if v["travas"]:
        if not e.em_pe or not aba or v["dentro"]:
            raise lm.LigacaoInvalida("as travas são para a viga que chega à alma do pilar e para antes das mesas dele")
        if w.forma != "I":
            raise lm.LigacaoInvalida("as travas pedem pilar de perfil I")
        t = v["t_reforco"] or v["espessura"]
        y0, y1 = (y + lado * w.tf for y, lado in zip(gl._extensao(e.w, e, e.Y), (1, -1)))  # noqa: SLF001
        fundo = math.floor(aba)
        c = rf.canto_do_enrijecedor(rf.acima(gl._raio(e.w.nome), 5.0), fundo, y1 - y0)  # noqa: SLF001
        feitas = []
        for letra, z in (("C", meio + altura / 2 + t / 2), ("B", meio - altura / 2 - t / 2)):
            f.chapa(f"TR{letra}{s}", e.p(0.0, 0.0, z + desce), e.X, e.Y, [(0.0, y0 + c), (c, y0), (fundo, y0), (fundo, y1), (c, y1), (0.0, y1 - c)], t, v["aco"])
            feitas.append(f"TR{letra}{s}")
        _soldar(f, v, f"ST{s}", apoio, feitas)
        _soldar(f, v, f"SA{s}", chapas[0], [*feitas, *chapas[1:]][:2])
    if v["atras"]:
        if w.forma != "I" or not aba:
            raise lm.LigacaoInvalida("o enrijecedor atrás é para a alma de um perfil I")
        t = v["t_reforco"] or v["espessura"]
        if e.em_pe:
            raise lm.LigacaoInvalida("o enrijecedor atrás é para a viga de apoio; no pilar, use as travas")
        baixo, cima = altura_livre(e, w)
        fundo = math.floor((w.b - w.tw) / 2)
        c = rf.canto_do_enrijecedor(rf.canto_da_alma(w.tf, gl._raio(e.w.nome)), fundo, cima - baixo)  # noqa: SLF001
        # no plano do meio das chapas da frente
        longe = [float((np.array(f.chapas[i].origem) - e.o) @ e.Y) * 1000 for i in chapas]
        f.chapa(f"EA{s}", e.p(-w.tw, sum(longe) / len(longe), 0.0), -e.X, e.Z, gl._retangulo(0.0, fundo, baixo, cima, c, (0, 3)), t, v["aco"])  # noqa: SLF001
        _soldar(f, v, f"SE{s}", apoio, [f"EA{s}"])
    if v["travas"] or v["atras"]:
        f.auto["t_reforco"] = v["espessura"]
