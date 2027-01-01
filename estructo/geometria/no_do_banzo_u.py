"""MET.37e: a chapa de nó (gusset) da treliça de banzos em U deitados, pedida na macro da tesoura ou montada na biblioteca de ligações. Sem Qt.

Ela fica no meio do U, soldada na face de dentro da alma dele, e entra entre as costas das duas cantoneiras de cada montante e diagonal. Onde o banzo quebra
ou encontra o montante do apoio, a chapa é uma só e se solda nos dois perfis. As cantoneiras que formam um U, encostadas nas mesas, ficam longe dela: a
ligação as troca pelas mesmas de costas.

MET.37f: a variação com as cantoneiras afastadas, em U. São duas chapas, uma no prolongamento de cada mesa do banzo, soldada de topo na ponta dela, e cada
cantoneira se solda por dentro da sua.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, replace
from types import SimpleNamespace

import numpy as np

from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

PERTO = 0.01                     # m, da ponta do perfil ao nó, para ele acabar ali
NO_MEIO = 0.02                   # cosseno: a barra na bissetriz da quebra se apoia nas duas metades
LONGE = 1e4                      # mm
ENCOSTO_MINIMO = 0.17            # seno de 10°: a barra que chega mais deitada do que isso não tem chapa
ABERTURA_MINIMA = math.radians(15.0)


@dataclass
class _Alma:
    """A face em que a chapa se solda. `a`: do nó para dentro do perfil; `g`: para onde a chapa sai; `face`: mm do nó até ela, em `g`; `mesas`: até onde o
    perfil vai para o lado da chapa. As cantoneiras param antes, onde a solda delas ainda se alcança, como na chapa de nó dos outros perfis."""
    ident: str
    a: np.ndarray
    g: np.ndarray
    face: float
    mesas: float


def _uni(v) -> np.ndarray:
    return np.asarray(v, float) / np.linalg.norm(v)


def _rumo(q, p) -> np.ndarray | None:
    """Para dentro do perfil que acaba em `p`; nada quando ele passa direto."""
    s = float(q.local(p)[0])
    return q.R[:, 0] if abs(s - q.s0) < PERTO else -q.R[:, 0] if abs(s - q.s1) < PERTO else None


def gerar(f: gl.Feito, pontas, recebem, v: dict) -> None:
    """`pontas`: as `nos_tipicos._Ponta` das barras do nó, de duas cantoneiras de costas; `recebem`: os prismas do banzo e, na quebra ou no apoio, os dois. `v`: os parâmetros
    da macro «chapa de nó»; com `no_banzo` em `NAS_ABAS`, as duas chapas no prolongamento das mesas."""
    nas_abas = v["no_banzo"] == lm.NAS_ABAS
    espessura, medidas = v["espessura"], v["medidas"] or 5.0
    p, N = pontas[0].p, _uni(np.cross(recebem[0].R[:, 0], pontas[0].G))
    X = _uni(np.cross(pontas[0].G, N))
    Y = np.cross(N, X)

    def dirs(v) -> np.ndarray:
        return np.array([float(v @ X), float(v @ Y)])

    def no_espaco(q) -> np.ndarray:
        return p + (q[0] * X + q[1] * Y) / 1000
    soma = _uni(sum(dirs(x.d) for x in pontas))
    almas = []
    for q in recebem:
        rumo = _rumo(q, p) if len(recebem) > 1 else None
        eixo = dirs(q.R[:, 0] if rumo is None else rumo)
        if rumo is None and eixo @ soma < 0:                 # passa direto pelo nó: conta o lado das barras
            eixo = -eixo
        g = np.array([-eixo[1], eixo[0]])
        # as mesas do U se abrem para a chapa; nos outros perfis, para onde vão as barras
        fora = dirs(q.R[:, 1]) if pf.perfil(q.nome).forma in ("U", "Ue") else soma
        g = g if g @ fora > 0 else -g
        G = g[0] * X + g[1] * Y
        mesas = 1000 * max(float((q.origem - p) @ G + y * (q.R[:, 1] @ G) + z * (q.R[:, 2] @ G)) for y, z in q.secao)
        almas.append(_Alma(q.id, eixo, g, mesas if nas_abas else gl._face_do_apoio(q, gl._pe(q, p), G, N, 0.0), mesas))
    duas = len(almas) == 2
    if duas and abs(almas[0].a @ almas[1].a) > 0.9999:       # em linha reta
        almas, duas = almas[:1], False
    # o canto de dentro entre os dois perfis tem menos de 180°, no apoio e na cumeeira; na quebra do banzo de baixo, mais
    aberto = duas and float(almas[0].a @ almas[1].g) < 0
    canto = np.linalg.solve(np.array([m.g for m in almas]), np.array([m.face for m in almas])) if duas else None

    def dela(d) -> list[_Alma]:
        """As almas de que a barra se afasta."""
        if not aberto:
            return almas
        lado = float(d @ (almas[0].a - almas[1].a)) / float(np.linalg.norm(almas[0].a - almas[1].a))
        return almas if abs(lado) < NO_MEIO else almas[:1] if lado > 0 else almas[1:]
    if nas_abas:
        for q in recebem:
            if pf.aba_inclinada(pf.perfil(q.nome)):
                raise lm.LigacaoInvalida("as abas deste U laminado são mais finas na ponta, e a chapa não ficaria no alinhamento delas: use a chapa de nó no meio")
            if abs(float(q.R[:, 1] @ N)) > 0.02 or float(dirs(q.R[:, 1]) @ soma) < 0.05:
                raise lm.LigacaoInvalida("as chapas no alinhamento das abas pedem o banzo em U deitado, aberto para os montantes e as diagonais")
        if espessura < (aba := max(pf.perfil(q.nome).tf for q in recebem)) - 0.01:
            f.avisar(f"a chapa de nó, de {espessura:g} mm, é mais fina que a aba do banzo, de {aba:g} mm".replace(".", ","))
    barras = []                                              # [ponta, D, W, meia largura, t, cobre]
    for x in pontas:
        perfil = pf.perfil(x.barra.perfil)
        if perfil.forma != ("2LU" if nas_abas else "2L") or abs(float(x.prisma.R[:, 1] @ N)) < 0.9998:
            raise lm.LigacaoInvalida("as chapas no alinhamento das abas pedem as duas cantoneiras afastadas, em U" if nas_abas else
                                     "a chapa de nó pede duas cantoneiras de costas, com ela no meio")
        if nas_abas and any(abs(pf.largura_interna(pf.perfil(q.nome)) - perfil.b) > 0.5 for q in recebem):
            raise lm.LigacaoInvalida("as cantoneiras não têm a largura de dentro do banzo: as chapas não ficariam no alinhamento das abas dele")
        if not nas_abas and abs(perfil.folga - espessura) > 0.05:
            raise lm.LigacaoInvalida("as barras do nó pedem chapas de espessuras diferentes")
        D, meia = _uni(dirs(x.d)), perfil.h / 2
        W, t = np.array([-D[1], D[0]]), 0.0
        for m in dela(D):
            sobe = float(D @ m.g)
            if sobe < ENCOSTO_MINIMO:
                raise lm.LigacaoInvalida("a barra chega quase paralela ao perfil que recebe a chapa")
            t = max(t, (m.mesas + v["folga"] + meia * abs(float(W @ m.g))) / sobe)
        barras.append([x, D, W, meia, t, v["cobre"] or gl._multiplo(max(60.0, 1.5 * perfil.h), medidas)])
    for b, c in itertools.combinations(barras, 2):
        cos = float(b[1] @ c[1])
        ang = math.acos(max(-1.0, min(1.0, cos)))
        if ang < ABERTURA_MINIMA:
            raise lm.LigacaoInvalida("duas barras do nó chegam quase na mesma direção")
        if (sen := math.sin(ang)) > 0.05:
            b[4], c[4] = max(b[4], (c[3] + v["folga"] + b[3] * cos) / sen), max(c[4], (b[3] + v["folga"] + c[3] * cos) / sen)
    pontos, pes = [], [[0.0, 0.0] if duas else [] for _ in almas]
    for b in barras:
        x, D, W, meia = b[:4]
        t = b[4] = gl._acima(b[4])
        cantos = [a * D + w * W for a in (t, t + b[5]) for w in (-meia - v["margem"], meia + v["margem"])]
        pontos += cantos
        for m in dela(D):                                    # o pé, na face de cada alma, medido do canto ou do nó
            pes[almas.index(m)] += [float((c - (canto if duas else 0.0)) @ m.a) for c in cantos[:2]]
        ponta = x.p + t / 1000 * x.d
        f.cortar(x.barra.id, ponta, x.p - gl.PARA_FORA * x.d, -x.d)
    for m, pe in zip(almas, pes):
        if not pe:
            continue
        lo, hi = medidas * math.floor(min(pe) / medidas + 1e-3), gl._multiplo(max(pe), medidas)
        base = canto if duas else m.face * m.g
        pontos += [base + s * m.a for s in ((0.0, max(hi, 2 * medidas)) if duas else (lo, hi))]
    contorno = _contorno(pontos, almas, aberto)
    if not duas:                                             # com os lados em múltiplos, como a chapa dos outros perfis
        from shapely.geometry import Polygon
        cantos = [b[4] * b[1] + a * b[1] + w * b[2] for b in barras for a in (0.0, b[5]) for w in (-b[3], b[3])] if len(barras) == 1 else ()
        contorno = _escrito(gl._em_medidas(Polygon(contorno), [(SimpleNamespace(face=almas[0].face, ident=almas[0].ident), almas[0].g)], medidas, cantos))
    # a face de dentro da chapa no plano da face de dentro da mesa, onde a cantoneira encosta
    fora = (pf.perfil(pontas[0].barra.perfil).b + espessura) / 2000 if nas_abas else 0.0
    for c, lado in enumerate((1, -1) if nas_abas else (0,)):
        chave, n = f"CH{c + 1}", str(c + 1) if c else ""
        f.chapa(chave, p + lado * fora * N, X, Y, contorno, espessura, v["aco"])
        f.nos.append(gl.ChapaDeNo(chave, tuple((m.ident, tuple(m.g), m.face) for m in almas), tuple(
            gl.PontaNaChapa(x.barra.id, x.k, (0.0, 0.0), tuple(D), tuple(t * D), cobre, 2 * meia) for x, D, _W, meia, t, cobre in barras)))
        for j, m in enumerate(almas):                        # na ponta da mesa as duas peças ficam de topo: penetração total
            f.soldar(f"S{n}{'ab'[j]}" if nas_abas else f"S{j + 1}" if j else "S", m.ident, [chave], {**v, "solda": ps.TOTAL} if nas_abas else v)
        f.soldar(f"SB{n}", chave, [x.barra.id for x in pontas], v, v["onde"], ps.DOIS_LADOS)
    f.auto["cobre"] = max(b[5] for b in barras)
    f.vista = gl.Vista(contorno, [], [[tuple(map(float, m.face * m.g + a * m.a + w * m.g)) for a, w in ((-300.0 if not duas else 0.0, 0.0), (300.0, 0.0), (300.0, -5.0), (-300.0 if not duas else 0.0, -5.0))]
                                      for m in almas] + [[tuple(map(float, (t + a) * D + w * W)) for a, w in ((0, -meia), (cobre + 80, -meia), (cobre + 80, meia), (0, meia))]
                                                         for _x, D, W, meia, t, cobre in barras], "Chapa de nó, de frente")


def _contorno(pontos, almas, aberto: bool) -> list[tuple]:
    """A menor chapa convexa com os pontos, sem o que entraria nos perfis."""
    from shapely.geometry import MultiPoint, Polygon
    from shapely.ops import unary_union
    fora = [Polygon([tuple(m.face * m.g + a * m.a + b * m.g) for a, b in ((-LONGE, 0), (LONGE, 0), (LONGE, LONGE), (-LONGE, LONGE))]) for m in almas]
    casco = MultiPoint([tuple(q) for q in pontos]).convex_hull
    if aberto:
        casco = casco.intersection(unary_union(fora))
    else:
        for lado in fora:
            casco = casco.intersection(lado)
    if casco.is_empty or casco.geom_type != "Polygon" or casco.area < 400.0:
        raise lm.LigacaoInvalida("não sobra chapa entre os perfis e as barras")
    return _escrito(casco)


def _escrito(casco) -> list[tuple]:
    from shapely.geometry import Polygon
    saida = [(round(x, 2), round(y, 2)) for x, y in casco.simplify(0.05).exterior.coords[:-1]]
    return saida if Polygon(saida).exterior.is_ccw else saida[::-1]


# --- a da biblioteca de ligações ------------------------------------------------------------------------------------------
def _em_u(nome: str) -> bool:
    return pf.perfil(nome).forma in ("U", "Ue")


def _abre_para(b, d) -> bool:
    """O U da barra se abre, no plano do nó, para o lado de `d`."""
    eixo, u, _v = (np.array(e) for e in bm.eixos_locais(b.inicio, b.fim, b.angulo))
    fora = np.asarray(d, float) - float(d @ eixo) * eixo
    return float(np.linalg.norm(fora)) > 0.1 and float(u @ _uni(fora)) > 0.99


def outro_perfil(edificio, todas: dict, ids: list[str]) -> str:
    """A outra metade do banzo `ids[0]`, na quebra dele, ou o montante do apoio, quando os dois são U abertos para as cantoneiras de `ids[1:]` e acabam no nó
    delas; vazio se não há. `todas`: `pecas_soldadas.pecas`."""
    if todas[ids[0]][0] != ps.BARRA or not _em_u(todas[ids[0]][1].perfil) or any(todas[i][0] != ps.BARRA or pf.perfil(todas[i][1].perfil).forma not in ("2L", "2LU") for i in ids[1:]):
        return ""
    banzo = todas[ids[0]][1]
    for p, longe in ((banzo.inicio, banzo.fim), (banzo.fim, banzo.inicio)):
        p = np.array(p, float)
        rumos = []
        for i in ids[1:]:
            b = todas[i][1]
            a, z = sorted((b.inicio, b.fim), key=lambda q: math.dist(q, p))
            if math.dist(a, p) > PERTO:
                break
            rumos.append(_uni(np.subtract(z, a)))
        else:
            soma = sum(rumos)
            do_banzo = _uni(np.subtract(longe, p))
            for b in edificio.barras_metalicas:
                ponta = next((z for a, z in ((b.inicio, b.fim), (b.fim, b.inicio)) if math.dist(a, p) < PERTO), None)
                if b.id in ids or ponta is None or not _em_u(b.perfil) or abs(float(_uni(np.subtract(ponta, p)) @ do_banzo)) > 0.9999:
                    continue
                if _abre_para(b, soma if float(np.linalg.norm(soma)) > 0.1 else rumos[0]) and _abre_para(banzo, rumos[0]):
                    return b.id
    return ""


def montar(obra, v: dict, f: gl.Feito, principal: str, barras: list[str]) -> bool:
    """A chapa soldada em dois perfis U, quando um deles está em `barras`, ou as do alinhamento das abas. Falso: o nó é de um perfil só, ou de outra forma."""
    nas_abas = v["no_banzo"] == lm.NAS_ABAS and "no_banzo" in lm.valendo(lm.NO, v)
    de = {i: obra.de[i][0] for i in (principal, *barras)}
    outros = [i for i in barras if _em_u(de[i].nome)]
    cantoneiras = [i for i in barras if pf.perfil(de[i].nome).forma == ("2LU" if nas_abas else "2L")]
    if nas_abas:
        if not _em_u(de[principal].nome):
            raise lm.LigacaoInvalida(f"{obra.nome(principal)} não é um perfil U: só ele tem abas para as chapas de nó continuarem")
        if len(outros) > 1 or not cantoneiras or len(cantoneiras) + len(outros) != len(barras):
            raise lm.LigacaoInvalida("as chapas no alinhamento das abas pedem montantes e diagonais de duas cantoneiras afastadas, em U")
        if not outros:
            return _num_banzo_so(obra, v, f, principal, cantoneiras)
    elif v["no_banzo"] != lm.NO_MEIO or v["prender"] != lm.SOLDADA or v["forma"] != lm.JUSTA or abs(v["desvio"]) > 0.05 or v["recuos"]:
        return False                                         # as de antes da MET.37e e as que esta chapa não atende: uma chapa por perfil
    if len(outros) != 1 or not _em_u(de[principal].nome) or not cantoneiras or len(cantoneiras) + 1 != len(barras):
        return False
    juntas = [(math.dist(p, q), p) for p, _n in gl._pontas(de[principal]) for q, _m in gl._pontas(de[outros[0]])]
    longe, no = min(juntas, key=lambda x: x[0])
    if longe > PERTO:
        return False
    if v["prender"] != lm.SOLDADA or v["forma"] != lm.JUSTA or abs(v["desvio"]) > 0.05 or v["recuos"]:
        raise lm.LigacaoInvalida(f"a chapa se solda em {obra.nome(principal)} e em {obra.nome(outros[0])}: use «{lm.SOLDADA}», o contorno «{lm.JUSTA}», e deixe vazios o deslocamento "
                                 "e a distância do nó a cada barra")
    _conferir_e_gerar(obra, v, f, principal, cantoneiras, no, outros)
    return True


def _num_banzo_so(obra, v: dict, f: gl.Feito, principal: str, cantoneiras: list[str]) -> bool:
    banzo = obra.de[principal][0]
    if v["forma"] != lm.JUSTA or abs(v["desvio"]) > 0.05 or v["recuos"]:
        raise lm.LigacaoInvalida(f"nas chapas no alinhamento das abas use o contorno «{lm.JUSTA}», e deixe vazios o deslocamento e a distância do nó a cada barra")
    no = min((p for p, _n in gl._pontas(obra.de[cantoneiras[0]][0])[:2]), key=lambda p: gl._da_reta(banzo, p))
    if gl._da_reta(banzo, no) > PERTO:
        raise lm.LigacaoInvalida(f"{obra.nome(cantoneiras[0])} não chega ao eixo de {obra.nome(principal)}")
    _conferir_e_gerar(obra, v, f, principal, cantoneiras, no, [])
    return True


def _conferir_e_gerar(obra, v: dict, f: gl.Feito, principal: str, cantoneiras: list[str], no, outros: list[str]) -> None:
    de, pontas = {i: obra.de[i][0] for i in (principal, *cantoneiras, *outros)}, []
    for i in cantoneiras:
        k, (p, n) = min(enumerate(gl._pontas(de[i])[:2]), key=lambda x: math.dist(x[1][0], no))
        if math.dist(p, no) > 0.025:
            raise lm.LigacaoInvalida(f"{obra.nome(i)} não chega ao encontro de {obra.nome(principal)} com {obra.nome((outros or cantoneiras)[0])}")
        a = de[principal].R[:, 0]
        pontas.append(SimpleNamespace(barra=SimpleNamespace(id=i, perfil=de[i].nome), prisma=de[i], p=np.asarray(no, float), d=-np.asarray(n, float), k=k,
                                      G=_uni(-n - float(-n @ a) * a)))
    gerar(f, pontas, [de[principal], *(de[i] for i in outros)], v)


def nas_abas(x) -> bool:
    return x.tipo == lm.NO and x.parametros.get("no_banzo") == lm.NAS_ABAS


def de_costas(edificio, ligacoes) -> list[tuple]:
    """[(barra, a mesma com as cantoneiras de costas)] das que formam um U nas chapas de nó novas: a chapa passa no meio delas."""
    ja, por_id, saida = {x.id for x in edificio.ligacoes_metalicas}, {b.id: b for b in edificio.barras_metalicas}, {}
    afastadas = {i for x in edificio.ligacoes_metalicas if nas_abas(x) for i in x.pecas[1:]}
    for x in ligacoes:
        if x.tipo != lm.NO or x.id in ja or nas_abas(x):
            continue
        for b in (por_id[i] for i in x.pecas[1:] if i in por_id and pf.perfil(por_id[i].perfil).forma == "2LU"):
            if b.id in afastadas:
                raise lm.LigacaoInvalida(f"{b.nome} tem na outra ponta chapas no alinhamento das abas do banzo, que pedem as cantoneiras afastadas: use aqui a mesma ligação")
            um, _dois = pf.separado(b.perfil)
            nome = f"2{um} ({f'{x.parametros["espessura"]:g}'.replace('.', ',')} mm)"
            if nome not in pf.catalogo():
                raise lm.LigacaoInvalida(f"{b.nome}: o catálogo tem as duas cantoneiras de costas com chapas de {', '.join(f'{t:g}'.replace('.', ',') for t in pf.CHAPAS_DA_DUPLA)} mm")
            saida[b.id] = (b, replace(b, perfil=nome))
    return list(saida.values())


def com_elas(edificio, viradas):
    """O edifício com estas barras no lugar das delas, sem copiar o resto."""
    import copy
    if not viradas:
        return edificio
    novas, outro = {b.id: n for b, n in viradas}, copy.copy(edificio)
    outro.barras_metalicas = [novas.get(b.id, b) for b in edificio.barras_metalicas]
    return outro
