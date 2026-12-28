"""As macros do cruzamento em X e da chapa horizontal em volta do pilar no 3D (MET.38b). Sem Qt.

As duas são as da calculadora: `aco.ligacao_contravento` sugere as medidas e monta as peças, com a chapa entre as barras de −Y e as de +Y. Aqui se leem as barras no
modelo, acha-se o plano em que elas se encostam e leva-se a montagem ao lugar. A barra que outra ligação já prende numa ponta fica onde está, e a chapa
vai até ela; a que está solta vai para a face da chapa, como na chapa de nó.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from types import SimpleNamespace

import numpy as np

from estructo.aco import ligacao_contravento as cv
from estructo.aco import ligacao_mef as mef
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lig
from estructo.aco.fabricacao import PARAFUSOS
from estructo.geometria import ligacoes_assento as la
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria.ligacoes_metalicas import Feito, Vista, _conferir_furos, _Obra, _uni
from estructo.geometria.solidos_metalicos import _desvios
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.ligacoes_modelo import LigacaoInvalida

COMO = {lm.CHAPA_NO_MEIO: cv.POR_CHAPA, lm.UM_PARAFUSO: cv.POR_PARAFUSO}
PRIMEIRA, SEGUNDA, BARRA, VIGA, VIGA_2 = "Primeira", "Segunda", "Barra", "Viga", "Viga 2"            # os nomes delas na montagem da calculadora
NO_PLANO = 0.9998                                           # cosseno: a face da barra encosta na chapa
PLANOS = 0.10                                               # m entre os planos em que as duas barras foram lançadas
ENCOSTA = 0.0015                                            # m: diferença que o aperto do parafuso fecha
DA_PONTA = 0.15                                             # m, do cruzamento à ponta das barras: mais perto que isso é um nó, e não um cruzamento
NAO_SE_CRUZAM = "não se cruzam"
FORA_DO_EIXO = 0.10                                         # m, do eixo da barra ao do pilar, em planta
DE_NIVEL = 0.002                                            # m/m
CHAPA = "CH1"
CENTRO_DO_VAO = 1e-6


@dataclass
class _Perfilada:
    """Uma barra de contraventamento no lugar em que as outras ligações a deixam, e como ela se encosta numa chapa de normal N."""
    ident: str
    nome: str                                               # o perfil de uma peça
    pecas: int
    a: np.ndarray                                           # as pontas do eixo da caixa da seção, no lugar
    b: np.ndarray
    ds: list                                                # o desvio de cada ponta que vem das outras ligações; vazio na barra solta
    dadas: tuple[bool, bool]                                # a ponta em que outra ligação dá o desvio
    costas: np.ndarray                                      # para fora da face que encosta, saindo da barra; na dupla, um dos dois sentidos
    ate: float                                              # m, do eixo à face; na dupla, zero: o meio dela é o da chapa
    quina: np.ndarray                                       # no plano da chapa, para o lado da quina
    cg: float                                               # m, do eixo da caixa ao centro de gravidade, para o lado da quina
    folga: float = 0.0                                      # mm entre as duas peças

    @property
    def u(self) -> np.ndarray:
        return _uni(self.b - self.a)

    @property
    def presa(self) -> bool:
        return bool(self.ds)


def _outras(obra: _Obra, i: str) -> lm.NoPerfil | None:
    """O que as outras ligações fazem na barra. O cruzamento vem depois da chapa em volta do pilar, e ela não o lê."""
    fora = lm.CRUZAMENTO if obra.x.tipo == lm.EM_VOLTA else ""
    return lm.dos_perfis(SimpleNamespace(ligacoes_metalicas=[x for x in obra.e.ligacoes_metalicas if x.id != obra.x.id and x.tipo != fora and i in x.pecas])).get(i)


def _ler(obra: _Obra, i: str, N, o_que: str) -> _Perfilada:
    q = obra.de[i][-1]                                      # na dupla, a da direita: o eixo é o mesmo nas duas
    if obra.tipo(i) != ps.BARRA:
        raise LigacaoInvalida(f"{obra.nome(i)} não é uma barra: {o_que} é ligação de contraventamentos")
    p = pf.perfil(q.nome)
    if p.forma not in ("L", "U", *pf.DE_COSTAS):
        raise LigacaoInvalida(f"{obra.nome(i)} é {p.nome}: {o_que} pede cantoneira ou perfil U, de uma peça ou de duas")
    largura, altura = q.R[:, 1], q.R[:, 2]
    dupla = p.forma in pf.DE_COSTAS
    um = pf.componente(p) if dupla else p
    # do canto da cantoneira saem as duas faces de fora; no U, só as costas da alma são planas
    faces = [(largura, altura, 0.0)] if dupla else [(-largura, altura if p.forma == "U" else -altura, p.b / 2000)]
    if p.forma == "L":
        faces.append((-altura, -largura, p.h / 2000))
    achada = next((c for c in faces if abs(float(c[0] @ N)) > NO_PLANO), None)
    if achada is None:
        raise LigacaoInvalida(f"{obra.nome(i)} não tem face plana para encostar na chapa nesta posição: gire o perfil")
    s = la._barra(i, um.nome).secao  # noqa: SLF001
    a, b = gl._pontas(q)[0][0], gl._pontas(q)[1][0]  # noqa: SLF001
    x = _outras(obra, i)
    ds = _desvios(x, a, b) if x is not None and x.desvios else []
    dadas = tuple(bool(ds) and k in x.desvios for k in (0, 1))
    if ds:
        a, b = a + ds[0], b + ds[1]
    return _Perfilada(i, um.nome, 2 if dupla else 1, a, b, ds, dadas, *achada[:1], achada[2], achada[1], s.h / 2 - s.yg if um.forma == "L" else 0.0, p.folga if dupla else 0.0)


# --- as medidas -------------------------------------------------------------------------------------------------------------------
def _pedido(v: dict, auto: dict, chave: str, sugerido: float) -> float:
    auto[chave] = sugerido
    return sugerido if v[chave] is None else float(v[chave])


def _parafusos(c: cv.Contravento, v: dict, auto: dict) -> None:
    diametro = v["diametro"] if v["diametro"] != lm.AUTOMATICO else min(PARAFUSOS, key=lambda k: abs(PARAFUSOS[k][0] - c.furos.d))
    d, furo = PARAFUSOS[diametro][:2]
    if v["diametro"] != lm.AUTOMATICO:                      # as distâncias usuais do diâmetro pedido
        c.entre_furos, c.ponta = 5.0 * math.ceil(3 * d / 5), 5.0 * math.ceil(1.75 * d / 5)
    auto["diametro"] = diametro
    c.furos = replace(c.furos, d=d, classe=v["classe"], folga=furo - d)
    if "passo" in v:
        c.entre_furos, c.ponta = _pedido(v, auto, "passo", c.entre_furos), _pedido(v, auto, "borda", c.ponta)


def _diagonal(b: _Perfilada, nome: str, angulo: float, n: int, atras: bool, gabarito: float | None, chave: str, auto: dict) -> lt.Diagonal:
    barra = la._barra(nome, b.nome)  # noqa: SLF001
    filas = lt.filas_da_barra(barra.secao, None)
    auto[chave] = round(1000 * (lt.gabarito_da_aba(barra.secao) if barra.secao.forma == "L" else filas[-1] - filas[0]), 1)
    return lt.Diagonal(barra, angulo, n=n, gabarito=gabarito, pecas=b.pecas, atras=atras)


def _montar(p: lt.Parametros, nomes: dict) -> mef.Ligacao:
    try:
        return lt.montar(p)
    except mef.LigacaoInvalida as erro:
        raise _recusa(erro, nomes) from None


def _recusa(erro: Exception, nomes: dict) -> LigacaoInvalida:
    """O motivo da calculadora com os nomes das peças do edifício."""
    texto = str(erro)
    for dela, daqui in nomes.items():
        texto = texto.replace(f"«{dela}»", daqui)
    return LigacaoInvalida(texto)


def _chapas(f: Feito, g: mef.Ligacao, lugar, v: dict) -> None:
    for x in g.pecas:
        if not x.barra:
            la._chapa(f, CHAPA, x, lugar, v["aco"])  # noqa: SLF001


def _vista(f: Feito, chapa: mef.Peca, g: mef.Ligacao, eixos: tuple, titulo: str) -> None:
    """A chapa de frente, em mm, com as barras."""
    no_plano = lambda x: (1000 * float(x @ eixos[0]), 1000 * float(x @ eixos[1]))  # noqa: E731
    contorno = [no_plano(x) for x in chapa.poligonos[0]]
    if ps._area(contorno) < 0:  # noqa: SLF001
        contorno.reverse()
    furos = [(*no_plano(b.centro), b.d + b.folga) for b in g.parafusos]
    _conferir_furos(f, contorno, furos, g.parafusos[0].d)
    f.vista = Vista(contorno, furos, [[no_plano(x) for x in q.poligonos[0]] for q in g.pecas if q.barra and ("aba na chapa" in q.nome or q.nome.endswith(" alma") or " alma, " in q.nome)
                                      and q.barra.startswith((PRIMEIRA, SEGUNDA, BARRA))], titulo)


# --- o cruzamento em X ------------------------------------------------------------------------------------------------------------------
def normal_do_cruzamento(obra: _Obra, i: str, j: str) -> np.ndarray:
    """A normal do plano das duas barras, que têm de se cruzar longe das pontas."""
    (pa, da, la_), (pb, db, lb) = ((q.origem + q.s0 * q.R[:, 0], q.R[:, 0], q.s1 - q.s0) for q in (obra.de[i][0], obra.de[j][0]))
    eixo, w = np.cross(da, db), pb - pa
    sen = float(np.linalg.norm(eixo))
    if sen < math.sin(math.radians(5.0)) or abs(float(w @ eixo)) / sen > PLANOS:
        raise LigacaoInvalida(f"{obra.nome(i)} e {obra.nome(j)} {NAO_SE_CRUZAM}")
    s, t = (float(np.cross(w, d) @ eixo) / sen ** 2 for d in (db, da))
    if not (DA_PONTA < s < la_ - DA_PONTA and DA_PONTA < t < lb - DA_PONTA):
        raise LigacaoInvalida(f"{obra.nome(i)} e {obra.nome(j)} {NAO_SE_CRUZAM} no meio delas: na ponta, use a chapa de nó")
    return eixo / sen


def _no_encontro(p, u, q, w, N) -> np.ndarray:
    """O ponto da reta (p, u) em que ela cruza a reta (q, w), vistas na direção N."""
    return p + float(np.cross(q - p, w) @ N) / float(np.cross(u, w) @ N) * u


def cruzar(obra: _Obra, v: dict, f: Feito) -> None:
    i, j = obra.x.pecas[:2]
    N, um = normal_do_cruzamento(obra, i, j), v["como"] == lm.UM_PARAFUSO
    a, b = (_ler(obra, x, N, "o cruzamento") for x in (i, j))
    # Y da montagem sai das costas da primeira para dentro da chapa; a segunda fica do mesmo lado ou atrás dela
    Y = a.costas if a.pecas == 1 else b.costas if b.pecas == 1 else N
    Y = _uni(float(Y @ N) * N)
    atras = b.pecas == 1 and float(b.costas @ Y) < 0
    if um and (a.pecas, b.pecas) != (1, 1):
        raise LigacaoInvalida("no cruzamento com um parafuso, cada barra tem uma peça só: use a chapa no meio")
    if um and not atras:
        raise LigacaoInvalida(f"{obra.nome(i)} e {obra.nome(j)} têm as costas para o mesmo lado: gire uma delas de 180° ou use a chapa no meio")
    (Xa, za), (Xb, zb) = ((_uni(np.cross(Y, x.quina)), x) for x in (a, b))
    Z = np.cross(Xa, Y)
    angulo = math.degrees(math.atan2(float(Xb @ Z), float(Xb @ Xa)))
    p = lt.Parametros(tipo=lt.CRUZAMENTO, casos={"Geometria": (0.0, 0.0)})
    n = (1, 1) if um else (int(v["na_primeira"]), int(v["na_segunda"]))
    barras = [_diagonal(a, PRIMEIRA, 0.0, n[0], False, v["gabarito_primeira"], "gabarito_primeira", f.auto),
              _diagonal(b, SEGUNDA, angulo, n[1], atras, v["gabarito_segunda"], "gabarito_segunda", f.auto)]
    p = cv.sugerir(p, barras, COMO[v["como"]])
    c = p.contra
    _parafusos(c, v, f.auto)
    # onde as faces estão ao longo de Y, no cruzamento
    # os centros de gravidade se cruzam no meio da chapa; com um parafuso, são as linhas dos furos que se cruzam nele
    pa, pb = (x.a + (x.cg + (lt.filas_da_barra(d.barra.secao, 0.0 if d.barra.secao.forma == "U" else d.gabarito)[0] if um else 0.0)) * x.quina for x, d in zip((a, b), barras))
    O, na_b = _no_encontro(pa, a.u, pb, b.u, N), _no_encontro(pb, b.u, pa, a.u, N)
    vao, no_eixo = 0.0, (float(O @ Y) + float(na_b @ Y)) / 2
    if um:
        faces = [float(O @ Y) + a.ate, float(na_b @ Y) - b.ate]
        vao = faces[1] - faces[0] if a.presa and b.presa else 0.0
        if vao < -ENCOSTA:
            raise LigacaoInvalida(f"{obra.nome(i)} entra {-1000 * vao:.0f} mm em {obra.nome(j)}: as chapas das pontas põem uma no lugar da outra")
    else:
        t = _espessura(obra, v, (a, b), atras, float(O @ Y) + a.ate, float(na_b @ Y) - b.ate, c.t)
        f.auto["espessura"] = c.t = t
        c.folga = _pedido(v, f.auto, "folga", c.folga)
        meia = t / 2000
        # o meio da chapa que cada barra pede
        faces = [float(O @ Y) + (a.ate + meia if a.pecas == 1 else 0.0), float(na_b @ Y) + (0.0 if b.pecas > 1 else -(b.ate + meia) if atras else b.ate + meia)]
    meio = _um_plano(obra, (a, b), faces, no_eixo)
    for x, face in zip((a, b), faces):
        _por_no_plano(f, x, (meio - face) * Y, x is b and not um)
    O = O + (meio - float(O @ Y)) * Y
    g = _montar(p, {PRIMEIRA: obra.nome(i), SEGUNDA: obra.nome(j)})
    lugar = la._Lugar(np.column_stack([Xa, Y, Z]), np.zeros(3), O)  # noqa: SLF001
    _chapas(f, g, lugar, v)
    if um and vao > ENCOSTA:
        _calco(f, v, c, O, Xa, Z, 1000 * vao)
    la._parafusos(obra, f, g, lugar, v, "")  # noqa: SLF001
    if not um:
        ub = math.cos(math.radians(angulo)) * lt.X + math.sin(math.radians(angulo)) * lt.Z
        comeca = [min(float(sinal * ub @ x) for q in g.pecas if q.barra == nome for x in q.poligonos[0]) for sinal, nome in ((1, SEGUNDA), (-1, SEGUNDA + cv.METADE))]
        f.cortar(j, O - comeca[1] * Xb, O + comeca[0] * Xb, Xb)
        _vista(f, next(q for q in g.pecas if not q.barra), g, _de_frente(Xa, Y, Z), "Chapa do cruzamento")


def _de_frente(X, Y, Z) -> tuple[np.ndarray, np.ndarray]:
    """Os eixos da montagem em que a chapa se vê como no edifício: o alto para cima e, na deitada, como está."""
    n = -Y if tuple(np.round(-Y, 6)) > (0.0, 0.0, 0.0) else Y
    alto = np.array([0.0, 0.0, 1.0]) if abs(n[2]) < 0.9 else np.array([0.0, 1.0, 0.0])
    v = _uni(alto - float(alto @ n) * n)
    u, E = np.cross(v, n), np.column_stack([X, Y, Z])
    return u @ E, v @ E


def _um_plano(obra: _Obra, barras, faces, soltas: float) -> float:
    """m, ao longo de Y: onde as duas se encostam. A barra que outra ligação prende manda."""
    postas = [y for x, y in zip(barras, faces) if x.presa]
    if len(postas) == 2 and obra.x.parametros.get("como") != lm.UM_PARAFUSO and abs(postas[0] - postas[1]) > ENCOSTA:
        raise LigacaoInvalida(f"as ligações das pontas deixam {obra.nome(barras[0].ident)} e {obra.nome(barras[1].ident)} em planos a {1000 * abs(postas[0] - postas[1]):.0f} mm um do outro, "
                              "e a mesma chapa não encosta nas duas: use a mesma espessura e a mesma posição nas chapas de nó das pontas")
    return sum(postas) / len(postas) if postas else soltas


def _espessura(obra: _Obra, v: dict, barras, atras: bool, face_a: float, face_b: float, usual: float) -> float:
    a, b = barras
    folgas = {x.folga for x in barras if x.pecas == 2}
    if len(folgas) > 1:
        raise LigacaoInvalida("as duas barras duplas têm afastamentos diferentes, e a chapa entra no meio das duas: use o mesmo nas duas")
    pede, porque = None, ""
    if folgas:
        pede, porque = folgas.pop(), "o afastamento da barra dupla"
    elif a.presa and b.presa and atras:
        pede, porque = round(1000 * (face_b - face_a), 1), "o vão que as chapas das pontas deixam entre as barras"
        if pede < 3.0:
            raise LigacaoInvalida(f"as chapas das pontas deixam {max(pede, 0.0):.0f} mm entre {obra.nome(a.ident)} e {obra.nome(b.ident)}: não cabe a chapa no meio. Ligue-as com um parafuso")
    if pede is None:
        return usual if v["espessura"] is None else float(v["espessura"])
    if v["espessura"] is not None and abs(v["espessura"] - pede) > 1000 * ENCOSTA:
        raise LigacaoInvalida(f"{porque} é de {pede:g} mm: use a chapa dessa espessura ou deixe-a vazia".replace(".", ","))
    return pede if v["espessura"] is None else float(v["espessura"])


def _por_no_plano(f: Feito, x: _Perfilada, vai, cortada: bool) -> None:
    """A barra solta vai inteira para a face da chapa. Na que outra ligação prende numa ponta só, a outra ponta fica dita quando esta macro a corta: o corte no meio
    não pode fazer as vezes de uma ligação na ponta (`solidos_metalicos._desvios`)."""
    if not x.presa:
        if np.linalg.norm(vai) > CENTRO_DO_VAO:
            f.desvios += [(x.ident, k, gl._t(vai)) for k in (0, 1)]  # noqa: SLF001
    elif cortada:
        f.desvios += [(x.ident, k, gl._t(x.ds[k])) for k in (0, 1) if not x.dadas[k]]  # noqa: SLF001


def _calco(f: Feito, v: dict, c: cv.Contravento, O, X, Z, t: float) -> None:
    lado = gl._acima(max(lig.borda_minima(c.furos.d), 1.5 * c.furos.d))  # noqa: SLF001
    f.chapa(CHAPA, O, X, Z, [(-lado, -lado), (lado, -lado), (lado, lado), (-lado, lado)], round(t, 1), v["aco"])
    f.avisar(f"Entre as duas barras entrou um calço de {t:.1f} mm, o vão que as chapas das pontas deixam. A calculadora confere o parafuso sem ele.".replace(".", ",", 1))


def pares(edificio, ids) -> list[list[str]]:
    """[a que passa, a outra] de cada duas das escolhidas que se cruzam, na ordem da escolha, sem cruzamento entre elas."""
    ja = {frozenset(x.pecas) for x in edificio.ligacoes_metalicas if x.tipo == lm.CRUZAMENTO}
    todas = ps.pecas(edificio)
    barras, saida = [i for i in ids if todas[i][0] == ps.BARRA], []
    with gl.muitas(edificio, len(barras)):
        for k, i in enumerate(barras):
            for j in barras[k + 1:]:
                if frozenset((i, j)) in ja or not gl._perto(todas[i], todas[j]):  # noqa: SLF001
                    continue
                try:
                    normal_do_cruzamento(_Obra(edificio, lm.LigacaoMetalica(tipo=lm.CRUZAMENTO, pecas=[i, j])), i, j)
                except LigacaoInvalida:
                    continue
                saida.append([i, j])
    return saida


# --- a chapa horizontal em volta do pilar ------------------------------------------------------------------------------------------------
@dataclass
class _Canto:
    """O pilar, as duas vigas em esquadro e a barra entre elas."""
    a: object                                               # `_Encontro` da viga do lado contrário à quina da barra
    b: object
    trocadas: bool                                          # a viga `a` é a segunda da ligação
    barra: _Perfilada
    ponta: int
    u: np.ndarray                                           # da barra, saindo do pilar
    eixo: np.ndarray                                        # o do pilar, na altura da barra
    angulo: float                                           # graus, da viga `a` à barra
    apoio: str


def _ler_o_canto(obra: _Obra) -> _Canto:
    pilar, v1, v2, i = obra.x.pecas[:4]
    alto = np.array([0.0, 0.0, 1.0])
    for x in (pilar, v1, v2):
        if pf.perfil(obra.de[x][0].nome).forma != "I":
            raise LigacaoInvalida(f"{obra.nome(x)} não é um perfil I ou H: a chapa em volta do pilar é ligação deles")
    q = obra.de[i][0]
    if abs(float(q.R[2, 0])) > DE_NIVEL:
        raise LigacaoInvalida(f"{obra.nome(i)} não é horizontal: a chapa em volta do pilar fica deitada, no plano das vigas")
    barra = _ler(obra, i, alto, "a chapa em volta do pilar")
    pe = min(obra.de[pilar], key=lambda w: gl._da_reta(w, (barra.a + barra.b) / 2))  # noqa: SLF001
    if abs(float(pe.R[2, 0])) < 0.9999:
        raise LigacaoInvalida(f"{obra.nome(pilar)} não está a prumo")
    k = 0 if math.dist(barra.a[:2], pe.origem[:2]) < math.dist(barra.b[:2], pe.origem[:2]) else 1
    perto, longe = (barra.a, barra.b) if k == 0 else (barra.b, barra.a)
    u = _uni(longe - perto)
    eixo = np.array([*pe.origem[:2], perto[2]])
    fora = perto - eixo
    if np.linalg.norm(fora - float(fora @ u) * u) > FORA_DO_EIXO or not -0.50 < float(fora @ u) < 1.0:
        raise LigacaoInvalida(f"{obra.nome(i)} não chega ao eixo de {obra.nome(pilar)}")
    vigas = []
    for x in (v1, v2):
        servem = [la._para_cima(e) for e in gl._encontros(obra, x, pilar)]  # noqa: SLF001
        servem = [e for e in servem if float(e.X @ u) > 0.1]
        if not servem:
            raise LigacaoInvalida(f"{obra.nome(i)} não sai do pilar entre {obra.nome(v1)} e {obra.nome(v2)}")
        e = min(servem, key=lambda e: abs(float(e.o[2]) - perto[2]))
        if abs(la._graus(e.tan)) > 0 or e.Z[2] < 0.9999:  # noqa: SLF001
            raise LigacaoInvalida(f"{obra.nome(x)} está inclinada ou girada: a chapa em volta do pilar pede as duas vigas de nível")
        w = e.o - eixo
        if abs(float(np.cross(e.X, w)[2])) > la.NO_EIXO:
            raise LigacaoInvalida(f"o eixo de {obra.nome(x)} não passa pelo de {obra.nome(pilar)}")
        vigas.append(e)
    if abs(float(vigas[0].X @ vigas[1].X)) > gl.ESQUADRO:
        raise LigacaoInvalida(f"{obra.nome(v1)} e {obra.nome(v2)} não estão em esquadro")
    topos = [float(e.o[2]) + pf.perfil(e.q.nome).h / 2000 for e in vigas]
    if abs(topos[0] - topos[1]) > ENCOSTA:
        raise LigacaoInvalida(f"os topos de {obra.nome(v1)} e {obra.nome(v2)} estão a {1000 * abs(topos[0] - topos[1]):.0f} mm um do outro: a chapa em volta do pilar pede os dois no mesmo nível")
    # a quina da barra fica para o lado da segunda viga da montagem
    trocadas = float(barra.quina @ vigas[0].X) > 0
    a, b = vigas[::-1] if trocadas else vigas
    na_altura = abs(float(pe.R[:, 2] @ a.X))
    if gl.ESQUADRO < na_altura < math.sqrt(1 - gl.ESQUADRO ** 2):
        raise LigacaoInvalida(f"{obra.nome(pilar)} está girado em relação às vigas")
    return _Canto(a, b, trocadas, barra, k, u, eixo, math.degrees(math.atan2(float(u @ b.X), float(u @ a.X))), lt.MESA if na_altura > 0.5 else lt.ALMA)


def _na_altura(v: dict, n: _Canto, pilar: str, altura, auto: dict) -> tuple[lt.Parametros, cv.Contorno]:
    """Os `Parametros` da chapa a `altura(espessura)` mm do eixo da viga `a`; sem ela, no meio da altura comum às duas."""
    barra = _diagonal(n.barra, BARRA, n.angulo, int(v["quantidade"]), float(n.barra.costas[2]) > 0 and n.barra.pecas == 1, v["gabarito"], "gabarito", auto)
    p = lt.Parametros(tipo=lt.CONTORNO, viga=la._barra(VIGA, n.a.q.nome), pilar=la._barra("Pilar", pilar), casos={"Geometria": (0.0,)},  # noqa: SLF001
                      contra=cv.Contravento(segunda=la._barra(VIGA_2, n.b.q.nome), recorte=float(v["recorte"])))  # noqa: SLF001
    p = cv.sugerir(p, [barra], onde=n.apoio)
    c = p.contra
    _parafusos(c, v, auto)
    c.t = n.barra.folga if n.barra.pecas == 2 else _pedido(v, auto, "espessura", c.t)
    if n.barra.pecas == 2:
        auto["espessura"] = c.t
        if v["espessura"] is not None and abs(v["espessura"] - c.t) > 0.05:
            raise LigacaoInvalida(f"o afastamento da barra dupla é de {c.t:g} mm, e a chapa entra nele: use a chapa dessa espessura ou deixe-a vazia".replace(".", ","))
    c.folga = _pedido(v, auto, "folga", c.folga)
    c.solda = _pedido(v, auto, "perna", round(math.sqrt(2) * c.solda, 1)) / math.sqrt(2)
    p = cv._sugerir_contorno(p)  # noqa: SLF001
    c = p.contra
    if altura is not None:
        c.no_z = altura(c.t)
    chaves = ("solda_segunda", "solda_primeira") if n.trocadas else ("solda_primeira", "solda_segunda")
    c.na_viga, c.no_pilar = (_pedido(v, auto, chave, x) for chave, x in zip(chaves, (c.na_viga, c.no_pilar)))
    return p, cv.contorno_do_pilar(p)


def em_volta(obra: _Obra, v: dict, f: Feito) -> None:
    pilar, v1, v2, i = obra.x.pecas[:4]
    n, nome = _ler_o_canto(obra), obra.de[obra.x.pecas[0]][0].nome
    nomes = {BARRA: obra.nome(i), **dict(zip((VIGA, VIGA_2) if not n.trocadas else (VIGA_2, VIGA), (obra.nome(v1), obra.nome(v2))))}
    da_primeira = float((n.b if n.trocadas else n.a).o[2] - n.a.o[2]) * 1000          # do eixo da viga `a` ao da primeira da ligação
    da_barra = 1000 * float(n.eixo[2] - n.a.o[2])
    para = 0.0 if n.barra.pecas == 2 else math.copysign(1.0, float(n.barra.costas[2]))         # da barra para a chapa

    def na_barra(t: float) -> float:
        """A chapa na altura em que a barra foi lançada; a que outra ligação já leva para o lado manda, e a chapa encosta nela."""
        return da_barra + (para * (1000 * n.barra.ate + t / 2) if n.barra.presa else 0.0)
    try:
        if v["altura"] is not None:
            p, _t = _na_altura(v, n, nome, lambda _t: da_primeira + float(v["altura"]), f.auto)
        else:
            try:
                p, _t = _na_altura(v, n, nome, na_barra, f.auto)
            except mef.LigacaoInvalida as erro:
                if n.barra.presa or "bate na mesa" not in str(erro):
                    raise
                p, _t = _na_altura(v, n, nome, None, f.auto)
                f.avisar(f"Na altura de {obra.nome(i)} a chapa bateria na mesa da viga: ela foi para a alma, e a barra vai {abs(p.contra.no_z - da_barra):.0f} mm "
                         f"para {'cima' if p.contra.no_z > da_barra else 'baixo'} com ela.")
    except mef.LigacaoInvalida as erro:
        raise _recusa(erro, nomes) from None
    f.auto["altura"] = round(p.contra.no_z - da_primeira, 1)
    g = _montar(p, nomes)
    zero = np.array([*n.eixo[:2], float(n.a.o[2])])
    lugar = la._Lugar(np.column_stack([n.a.X, n.b.X, [0.0, 0.0, 1.0]]), np.zeros(3), zero)  # noqa: SLF001
    _chapas(f, g, lugar, v)
    la._parafusos(obra, f, g, lugar, v, "")  # noqa: SLF001
    # de fábrica numa viga só: nas duas, elas sairiam da oficina presas uma na outra
    filete = {"solda": ps.FILETE, "perna": round(math.sqrt(2) * p.contra.solda, 1), "lados": ps.DOIS_LADOS}
    f.soldar("S1", v1, [CHAPA], filete)
    f.soldar("S2", v2, [CHAPA], filete, ps.OBRA)
    # a barra vai para a face da chapa, com o centro de gravidade no eixo do pilar
    b, ponta = n.barra, n.barra.a if n.ponta == 0 else n.barra.b
    centro = ponta + b.cg * b.quina
    fora = n.eixo - centro
    lado = fora - float(fora @ n.u) * n.u
    face = zero[2] + p.contra.no_z / 1000 - para * (p.contra.t / 2000 + b.ate)
    vai = np.array([lado[0], lado[1], face - ponta[2]]) + (b.ds[n.ponta] if b.presa else 0.0)
    f.desvios.append((i, n.ponta, gl._t(vai)))  # noqa: SLF001
    r = cv.contorno_do_pilar(p).barra.r
    corte = np.array([*n.eixo[:2], face]) + r * n.u - b.cg * b.quina
    ate = min(float((ponta - corte) @ n.u), 0.0) - 0.005
    f.cortar(i, corte, corte + ate * n.u, -n.u)
    _vista(f, next(q for q in g.pecas if not q.barra), g, (np.array([1.0, 0.0, 0.0]) @ lugar.E, np.array([0.0, 1.0, 0.0]) @ lugar.E), "Chapa em volta do pilar, de cima")


def quartetos(edificio, ids) -> list[list[str]]:
    """[pilar, viga, viga, barra] das peças escolhidas, com as vigas na ordem da escolha: uma ligação por barra em cada pilar."""
    todas = ps.pecas(edificio)
    ja = {(x.pecas[0], x.pecas[-1]) for x in edificio.ligacoes_metalicas if x.tipo == lm.EM_VOLTA}

    def em_pe(i: str) -> bool:
        t, o = todas[i]
        return t == ps.PILAR or t == ps.BARRA and abs(o.fim[2] - o.inicio[2]) > 0.98 * math.dist(o.inicio, o.fim)

    def leve(i: str) -> bool:
        t, o = todas[i]
        return t == ps.BARRA and pf.perfil(o.perfil).forma in ("L", "U", *pf.DE_COSTAS)
    pilares, barras = [i for i in ids if em_pe(i)], [i for i in ids if not em_pe(i) and leve(i)]
    vigas = [i for i in ids if i not in pilares and i not in barras]
    saida, recusadas = [], []
    for pilar in pilares:
        for barra in barras:
            if (pilar, barra) in ja:
                continue
            for k, a in enumerate(vigas):
                for b in vigas[k + 1:]:
                    quatro = [pilar, a, b, barra]
                    try:
                        _ler_o_canto(_Obra(edificio, lm.LigacaoMetalica(tipo=lm.EM_VOLTA, pecas=quatro)))
                    except LigacaoInvalida:
                        recusadas.append(quatro)
                        continue
                    saida.append(quatro)
    return saida or (recusadas if len(recusadas) == 1 else [])          # quatro peças e nenhuma servem: a macro diz por quê
