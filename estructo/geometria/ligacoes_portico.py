"""As macros de joelho e de cumeeira de pórtico no 3D (AS.4h), com perfil de altura constante ou variável. Sem Qt.

A ligação é a mesma da calculadora: `aco.ligacao_portico` sugere as medidas e monta as peças num sistema próprio. Aqui se leem do modelo as mesas das
duas barras, monta-se a ligação com o ângulo, a altura e a inclinação delas no nó e leva-se o resultado ao lugar, com as mesas de fora por referência.
As quatro mesas montadas têm de cair em cima das do modelo; senão a macro recusa.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import ligacao_mef as mef
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aco import materiais as mt
from estructo.aco.secoes import na_altura
from estructo.geometria.ligacoes_metalicas import ALEM, Feito, Vista, _conferir_furos, _Obra, _uni
from estructo.geometria.solidos_metalicos import ALCANCE, ESTICA
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.ligacoes_modelo import LigacaoInvalida

X_, Z_ = np.array([1.0, 0.0, 0.0]), np.array([0.0, 0.0, 1.0])
VIGA, PILAR = "Viga", "Pilar"                               # os nomes das barras dentro da montagem
NO_PLANO = 0.0005                                           # m: as almas das duas barras no mesmo plano
PARALELAS = 0.99995                                         # cosseno, das larguras das duas
ENCAIXE = 0.001                                             # m, entre a mesa montada e a do modelo
QUEBRA_MINIMA = math.radians(1.0)                           # com menos, as mesas de fora da cumeeira não se cruzam num ponto
EM_PE = math.radians(45.0)                                  # a peça mais inclinada que isto é o pilar do joelho
SEGUE = 0.50                                                # m, do pilar além da viga, para ele continuar

CHAPAS = {lm.EM_PE: po.VERTICAL, lm.DEITADA: po.HORIZONTAL, lm.NO_CANTO: po.DIAGONAL, lm.NA_BISSETRIZ: po.DIAGONAL, lm.A_PRUMO: po.VERTICAL}
LADOS = {lm.MISULA_EMBAIXO: po.EMBAIXO, lm.MISULA_EM_CIMA: po.EM_CIMA, lm.MISULA_DOIS: po.DOIS_LADOS}
FINS = {lm.PONTA_RETA: po.RETO, lm.PONTA_INCLINADA: po.INCLINADO, lm.PONTA_CONTINUA: po.CONTINUA}
SIGLAS = (("Chapa de topo", "CH"), ("Chapa do canto", "CH"), ("Chapa de fechamento", "TP"), ("Mísula, mesa", "MM"), ("Mísula, alma", "MA"),
          ("Enrijecedor da viga", "EV"), ("Enrijecedor", "EN"), ("Diagonal", "ED"), ("Nervura", "NV"))


# --- as barras do modelo ------------------------------------------------------------------------------------------------
@dataclass
class _Reta:
    """Uma peça do modelo no plano das almas, vista do nó para dentro dela."""
    ident: str
    nome: str                                               # do perfil
    perto: np.ndarray                                       # a ponta do lado do nó, no eixo
    u: np.ndarray                                           # do nó para dentro, no eixo
    mesas: list                                             # [(ponto, direção para dentro, normal para fora)] da face de fora de cada mesa
    tf: float                                               # m
    continua: bool = False                                  # a peça passa do nó

    def fora(self, para: np.ndarray) -> tuple:
        """A mesa do lado de `para`, no plano do meio da espessura, e a outra."""
        a, b = sorted(self.mesas, key=lambda m: -float(m[2] @ para))
        return tuple((p - self.tf / 2 * n, d, n) for p, d, n in (a, b))


def _reta(ident: str, prismas, no: np.ndarray) -> _Reta:
    """`prismas`: um só ou os lances em linha de um pilar."""
    q0, q1 = min(prismas, key=lambda q: float((q.origem + q.s0 * q.R[:, 0]) @ prismas[0].R[:, 0])), \
        max(prismas, key=lambda q: float((q.origem + q.s1 * q.R[:, 0]) @ prismas[0].R[:, 0]))
    q = min(prismas, key=lambda q: max(0.0, *(k * (float((no - q.origem) @ q.R[:, 0]) - s) for k, s in ((-1, q.s0), (1, q.s1)))))
    p = pf.perfil(q.nome)

    def linha(qual):
        de, ate = (q.origem + s * q.R[:, 0] + qual([c[1] for c in secao]) * q.R[:, 2] for s, secao in ((q.s0, q.secao), (q.s1, q.secao1 or q.secao)))
        return de, _uni(ate - de)
    eixo, d = linha(lambda vs: (min(vs) + max(vs)) / 2)
    comeco, fim = (r.origem + s * r.R[:, 0] for r, s in ((q0, q0.s0), (q1, q1.s1)))
    comeco, fim = (eixo + float((x - eixo) @ d) * d for x in (comeco, fim))
    longe = [float((no - x) @ d) * k for x, k in ((comeco, 1), (fim, -1))]          # do nó a cada ponta, para dentro da peça
    na_primeira = abs(longe[0]) <= abs(longe[1])
    continua = min(longe) > SEGUE + p.h / 1000
    if continua:                                            # segue para os dois lados: o corpo dela é o de baixo
        na_primeira = d[2] < 0
    k = 1.0 if na_primeira else -1.0
    mesas = []
    for qual, lado in ((max, 1.0), (min, -1.0)):
        ponto, direcao = linha(qual)
        n = lado * q.R[:, 2]
        mesas.append((ponto, k * direcao, _uni(n - (n @ direcao) * direcao)))
    return _Reta(ident, q.nome, comeco if na_primeira else fim, k * d, mesas, p.tf / 1000, continua)


def _cruzam(a, da, b, db) -> np.ndarray:
    """O ponto da primeira reta mais perto da segunda; as duas estão no mesmo plano."""
    c = float(da @ db)
    w = b - a
    return a + float(w @ da - c * (w @ db)) / (1.0 - c * c) * da


def _eixo(q) -> tuple[np.ndarray, np.ndarray]:
    m0, m1 = (sum(f([c[1] for c in s]) for f in (min, max)) / 2 for s in (q.secao, q.secao1 or q.secao))
    a, b = q.origem + q.s0 * q.R[:, 0] + m0 * q.R[:, 2], q.origem + q.s1 * q.R[:, 0] + m1 * q.R[:, 2]
    return a, b


def _grupos(prismas) -> list[list]:
    """Os lances do pilar que seguem em linha contam como uma peça só."""
    saida: list[list] = []
    for q in prismas:
        for g in saida:
            w = q.origem - g[0].origem
            d = g[0].R[:, 0]
            if abs(float(q.R[:, 0] @ d)) > PARALELAS and np.linalg.norm(w - (w @ d) * d) < NO_PLANO and abs(d[2]) > 0.99 and q.id == g[0].id:
                g.append(q)
                break
        else:
            saida.append([q])
    return saida


def _encontro(qa, qb) -> tuple[np.ndarray, float] | None:
    """(o ponto em que os eixos se cruzam, quanto falta até a ponta mais longe) ou None, com as duas fora do mesmo plano."""
    ya, yb = qa[0].R[:, 1], qb[0].R[:, 1]
    (a0, a1), (b0, b1) = _eixo(qa[0]), _eixo(qb[0])
    if abs(float(ya @ yb)) < PARALELAS or abs(float((b0 - a0) @ ya)) > NO_PLANO:
        return None
    da, db = _uni(a1 - a0), _uni(b1 - b0)
    if np.linalg.norm(np.cross(da, db)) > math.sin(QUEBRA_MINIMA):
        no = _cruzam(a0, da, b0, db)
    else:                                                   # em linha: o meio das duas pontas mais próximas
        x, y = min(((p, q) for p in (a0, a1) for q in (b0, b1)), key=lambda t: float(np.linalg.norm(t[0] - t[1])))
        no = (x + y) / 2
    falta = 0.0
    for qs, d in ((qa, da), (qb, db)):
        ss = [float((p - no) @ d) for q in qs for p in _eixo(q)]
        falta = max(falta, min(ss), -max(ss))
    return no, falta


def _achar(obra: _Obra, a: str, b: str) -> list[tuple[_Reta, _Reta]]:
    """As duas peças em cada lugar em que elas se encontram, nas repetições do pavimento inclusive."""
    for i in (a, b):
        p = pf.perfil(obra.de[i][0].nome)
        if p.forma != "I":
            raise LigacaoInvalida(f"{obra.nome(i)} não é um perfil I ou H: o joelho e a cumeeira são ligações deles")
    saida, torta = [], False
    for qa in _grupos(obra.de[a]):
        for qb in _grupos(obra.de[b]):
            achado = _encontro(qa, qb)
            if achado is None:
                torta = True
                continue
            no, falta = achado
            if falta <= ALEM + max(pf.perfil(q[0].nome).h for q in (qa, qb)) / 1000:
                saida.append((_reta(a, qa, no), _reta(b, qb, no)))
    if not saida:
        raise LigacaoInvalida(f"as almas de {obra.nome(a)} e {obra.nome(b)} não estão no mesmo plano" if torta else
                              f"as pontas de {obra.nome(a)} e {obra.nome(b)} não se encontram")
    return saida


def pares(edificio, tipo: str, ids) -> list[tuple[str, str]]:
    """[(viga, pilar)] ou [(viga, viga)] das peças escolhidas que formam o joelho ou a cumeeira e ainda não têm ligação entre elas."""
    from estructo.geometria.ligacoes_metalicas import _perto, muitas
    ja = {frozenset(x.pecas[:2]) for x in edificio.ligacoes_metalicas if x.tipo in (*lm.DE_PONTA, *lm.DE_PORTICO, *lm.DE_EMENDA)}
    todas, saida = ps.pecas(edificio), []
    with muitas(edificio, len(ids)):
        for k, i in enumerate(ids):
            for j in ids[k + 1:]:
                if frozenset((i, j)) in ja or not _perto(todas[i], todas[j]):
                    continue
                try:
                    obra = _Obra(edificio, lm.LigacaoMetalica(tipo=tipo, pecas=[i, j]))
                    _achar(obra, i, j)
                except LigacaoInvalida:
                    continue
                em_pe = [abs(float(_uni(np.subtract(*_eixo(obra.de[n][0])))[2])) > math.sin(EM_PE) for n in (i, j)]
                if tipo == lm.JOELHO and em_pe[0] != em_pe[1]:
                    saida.append((j, i) if em_pe[0] else (i, j))
                elif tipo == lm.CUMEEIRA and not any(em_pe):
                    saida.append((i, j))
    return saida


# --- a montagem ---------------------------------------------------------------------------------------------------------
@dataclass
class _Lugar:
    """Do sistema da montagem ao edifício: gira com os eixos e leva o ponto `de` ao ponto `para`."""
    E: np.ndarray                                           # colunas: X, Y e Z da montagem
    de: np.ndarray = None
    para: np.ndarray = None

    def ponto(self, p) -> np.ndarray:
        return self.para + self.E @ (np.asarray(p, float) - self.de)


def _no_nome(r: _Reta, nome: str, fora: tuple, dentro: tuple, h: float | None) -> tuple[lt.Barra, float]:
    """A barra da montagem com a altura e a inclinação que o perfil tem no nó."""
    (a, da, n), (b, db, _n) = fora, dentro
    cone = -float(db @ n) / float(db @ da)
    medidas, aco = pf.medidas_do_variavel(r.nome), mt.aco("ASTM A572 Gr. 50")
    if h is None:                                           # a altura no esquadro da mesa de fora, na ponta da peça; daí se acerta
        pe = a + float((r.perto - a) @ da) * da
        h = float((a - b) @ n) - float((pe - b) @ da) / float(db @ da) * float(db @ n) + r.tf
    if not medidas:
        return lt.Barra(nome, na_altura(r.nome, 0.5), aco), h
    ponta = 0 if (medidas[1] - medidas[0]) * cone >= 0 else 1
    comprimento = abs(medidas[1] - medidas[0]) / 1000 / abs(cone) if abs(cone) > 1e-9 else 1e9
    return lt.Barra(nome, replace(na_altura(r.nome, float(ponta)), h=h), aco, ponta, comprimento), h


def _medidas(v: dict, tipo: str, viga: lt.Barra, pilar: lt.Barra | None, angulos: tuple[float, float], continua: bool, auto: dict) -> lt.Parametros:
    """Os `Parametros` da calculadora com o que o usuário pediu; em `auto`, o que ele deixou em aberto."""
    vale = lm.valendo(tipo, v)
    chapa = CHAPAS[v["posicao_chapa"]]
    tem = lambda c: c in vale and bool(v[c])  # noqa: E731
    fim = FINS.get(v["fim"], po.CONTINUA if continua and chapa == po.VERTICAL else po.RETO) if "fim" in vale else po.RETO
    parafusada = v["uniao"] == lm.PARAFUSADA
    q = po.Portico(angulo=angulos[0], angulo_outro=angulos[1], chapa=chapa, parafusada=parafusada,
                   misula=po.NENHUMA if v["misula"] == lm.SEM_MISULA else po.SOLDADA, misula_lado=LADOS.get(v["misula"], po.EMBAIXO),
                   enrijecedor_viga=float(tem("enrijecer_viga")), nervura=float(tem("nervura")), fim=fim, sobra_pilar=10.0,
                   tampa=float(tem("tampa")))
    p = po.sugerir(lt.JOELHO if tipo == lm.JOELHO else lt.CUMEEIRA, viga, pilar, q)
    q = p.portico
    if chapa == po.DIAGONAL or not tem("enrijecer"):
        p.enrijecedores = 0.0

    def medida(chave: str, dono, campo: str) -> None:
        if chave in vale:
            auto[chave] = getattr(dono, campo)
            if v[chave] is not None:
                setattr(dono, campo, float(v[chave]))
    p.sobra_lat = v["sobra_lado"]
    p.casos = {"Geometria": (0.0,) * 6}
    if tem("diagonal"):
        q.diagonal = lt._chapa(0.8 * 1000 * viga.secao.tf)  # noqa: SLF001
    for x in (("espessura", p, "t_chapa"), ("misula_h", q, "misula_h"), ("misula_l", q, "misula_l"), ("misula_b", q, "misula_b"), ("misula_tf", q, "misula_tf"),
              ("misula_tw", q, "misula_tw"), ("t_tampa", q, "tampa"), ("t_enrijecedor", p, "enrijecedores"), ("t_diagonal", q, "diagonal")):
        medida(*x)
    for chave, campo in (("perna_mesa", "solda_mesa"), ("perna", "solda_alma")):
        auto[chave] = round(2 ** 0.5 * getattr(p, campo), 1)
        if v[chave] is not None:
            setattr(p, campo, v[chave] / 2 ** 0.5)
    if parafusada:
        _furos(p, v, auto)
    porta = viga if chapa == po.HORIZONTAL else pilar
    if "sobra_pilar" in vale and porta is not None:
        # a ponta reta é no esquadro da mesa de fora: com a altura variável ela desce até lá, e o enrijecedor tem de caber embaixo
        desce = 1000 * max(0.0, -porta.cone) * porta.secao.h
        q.sobra_pilar = max(10.0, 5.0 * math.ceil((desce + p.enrijecedores / 2 + 10.0 - p.sobra_sup) / 5)) if desce else 10.0
        medida("sobra_pilar", q, "sobra_pilar")
    return p


def _furos(p: lt.Parametros, v: dict, auto: dict) -> None:
    from estructo.aco.fabricacao import PARAFUSOS
    diametro = v["diametro"] if v["diametro"] != lm.AUTOMATICO else min(PARAFUSOS, key=lambda k: abs(PARAFUSOS[k][0] - p.furos.d))
    d, furo = PARAFUSOS[diametro][:2]
    ys = sorted({y for y, _z in p.furos.posicoes})
    auto["gabarito"] = ys[-1] - ys[0]
    if v["gabarito"] is not None:
        ys = [-v["gabarito"] / 2, v["gabarito"] / 2]
    p.furos = replace(p.furos, d=d, classe=v["classe"], folga=furo - d, posicoes=[(y, 0.0) for y in ys])
    po.furar(p)
    auto.update(sobra_cima=p.sobra_sup, sobra_baixo=p.sobra_inf)
    p.sobra_sup = p.sobra_sup if v["sobra_cima"] is None else v["sobra_cima"]
    p.sobra_inf = p.sobra_inf if v["sobra_baixo"] is None else v["sobra_baixo"]
    barras = [po.barra_na_chapa(p)]
    if p.tipo == lt.CUMEEIRA or p.portico.chapa == po.DIAGONAL:
        barras.append(po.outra_na_chapa(p))
    baixo, cima = (1000 * z for z in po.limites_da_chapa(p, *barras))
    zs = sorted({z for _y, z in p.furos.posicoes}, reverse=True)
    if v["sobra_cima"] is not None and len(zs) > 1:         # a fila de fora sai com a sobra que já não a comporta
        from estructo.aco.ligacoes import borda_minima
        zs = [z for z in zs if z <= cima - borda_minima(d) + 0.5]
    pedidos = bool(v["linhas"] or v["passos"] or v["borda"] is not None)
    if pedidos:
        n = v["linhas"] or (len(v["passos"].split(";")) + 1 if v["passos"] else len(zs))
        borda = v["borda"] if v["borda"] is not None else cima - zs[0]
        vaos = lm.passos(v["passos"], n - 1) if v["passos"] else [(cima - baixo - 2 * borda) / (n - 1)] * (n - 1) if n > 1 else []
        zs = [cima - borda - sum(vaos[:k]) for k in range(n)]
    auto.update(linhas=len(zs), borda=cima - zs[0], diametro=diametro)
    if len(zs) > 1:
        auto["passos"] = "; ".join(f"{a - b:.0f}" for a, b in zip(zs, zs[1:]))
    p.furos.posicoes = [(y, z) for z in zs for y in ys]


def _iguais(a: str, b: str) -> bool:
    """O mesmo perfil, a altura variável escrita em qualquer sentido."""
    m, n = pf.medidas_do_variavel(a), pf.medidas_do_variavel(b)
    return a == b or bool(m) and bool(n) and (sorted(m[:2]), *m[2:]) == (sorted(n[:2]), *n[2:])


def _mesas_montadas(g: mef.Ligacao, barra: str) -> list[mef.Peca]:
    return [x for x in g.pecas if x.barra == barra and "mesa" in x.nome]


def _linha(x: mef.Peca, lugar: _Lugar) -> tuple[np.ndarray, np.ndarray]:
    """As duas pontas do meio da mesa, no sistema da montagem ou, com o lugar já achado, no edifício."""
    c = np.vstack(x.poligonos)
    c = np.unique(np.round(np.column_stack([c[:, 0], c[:, 2]]), 9), axis=0)
    i, j = np.unravel_index(np.argmax(np.linalg.norm(c[:, None] - c[None], axis=2)), (len(c), len(c)))
    a, b = (np.array([p[0], 0.0, p[1]]) for p in (c[i], c[j]))
    return (a, b) if lugar.de is None else (lugar.ponto(a), lugar.ponto(b))


def _longe(ponto, mesa) -> np.ndarray:
    p, d, _n = mesa
    w = ponto - p
    return w - float(w @ d) * d


def _montar(v: dict, tipo: str, a: _Reta, b: _Reta) -> tuple[mef.Ligacao, _Lugar, lt.Parametros, dict]:
    """Monta no lugar. A altura das barras no nó sai por aproximações: a primeira é a da ponta da peça."""
    if tipo == lm.JOELHO:
        fora_a, fora_b = a.fora(-b.u), b.fora(-a.u)
        Z = -fora_b[0][1]
        X = _uni(a.u - float(a.u @ Z) * Z)
        angulos = (math.degrees(math.asin(float(fora_a[0][1] @ Z))), 0.0)
    else:
        Y = _uni(np.cross(a.mesas[0][2], a.u))
        cima = np.array([0.0, 0.0, 1.0]) - Y[2] * Y
        if np.linalg.norm(cima) < 0.5:
            raise LigacaoInvalida("as almas das duas vigas estão deitadas: a cumeeira pede as duas de pé")
        Z = _uni(cima)
        X = _uni(a.u - float(a.u @ Z) * Z)
        fora_a, fora_b = a.fora(Z), b.fora(Z)
        if float(b.u @ X) > -0.1:
            raise LigacaoInvalida("as duas vigas saem do nó para o mesmo lado")
        angulos = tuple(math.degrees(math.atan2(float(m[1] @ Z), abs(float(m[1] @ X)))) for m in (fora_a[0], fora_b[0]))
        if not _iguais(a.nome, b.nome):
            raise LigacaoInvalida("as duas vigas da cumeeira têm de ter o mesmo perfil")
    lugar = _Lugar(np.column_stack([X, np.cross(Z, X), Z]))
    alturas, nomes = [None, None], (VIGA, PILAR if tipo == lm.JOELHO else VIGA + lt.OUTRO)
    for _ in range(30):
        viga, alturas[0] = _no_nome(a, VIGA, *fora_a, alturas[0])
        pilar = None
        if tipo == lm.JOELHO:
            pilar, alturas[1] = _no_nome(b, PILAR, *fora_b, alturas[1])
        auto: dict = {}
        try:
            p = _medidas(v, tipo, viga, pilar, angulos, b.continua, auto)
            g = lt.montar(p)
        except mef.LigacaoInvalida as erro:
            raise LigacaoInvalida(str(erro)) from None
        lugar.de = lugar.para = None
        # as mesas de fora se cruzam no mesmo canto; na cumeeira reta, o que manda é a ponta das vigas
        pares_ = []
        for nome, (fora, dentro) in zip(nomes, (fora_a, fora_b)):
            mesas = _mesas_montadas(g, nome)
            n = lugar.E.T @ fora[2]
            mesas.sort(key=lambda x: -float(np.mean(_linha(x, lugar), axis=0) @ n))
            pares_.append(list(zip(mesas, (fora, dentro))))
        (m0, m1), (p0, p1) = _linha(pares_[0][0][0], lugar), _linha(pares_[1][0][0], lugar)
        if np.linalg.norm(np.cross(_uni(m1 - m0), _uni(p1 - p0))) > math.sin(QUEBRA_MINIMA):
            lugar.de = _cruzam(m0, _uni(m1 - m0), p0, _uni(p1 - p0))
            lugar.para = _cruzam(*fora_a[0][:2], *fora_b[0][:2])
        else:
            meio, alvo = np.mean([np.vstack(x.poligonos).mean(0) for x in g.pecas if x.nome.startswith("Chapa")], axis=0), (a.perto + b.perto) / 2
            lugar.de = m0 + float((meio - m0) @ _uni(m1 - m0)) * _uni(m1 - m0)
            lugar.para = fora_a[0][0] + float((alvo - fora_a[0][0]) @ fora_a[0][1]) * fora_a[0][1]
        erros = []
        for k, par in enumerate(pares_):
            for j, (x, mesa) in enumerate(par):
                w = [_longe(q, mesa) for q in _linha(x, lugar)]
                erros.append(max(float(np.linalg.norm(c)) for c in w))
                if j == 1 and (k == 0 or tipo == lm.JOELHO) and pf.medidas_do_variavel((a, b)[k].nome):
                    alturas[k] -= float(np.mean(w, axis=0) @ mesa[2])
        if max(erros) < 1e-5:
            break
    if max(erros) > ENCAIXE:
        raise LigacaoInvalida("as duas vigas não chegam à cumeeira com a mesma altura" if tipo == lm.CUMEEIRA else
                              "a ligação montada não acompanha as mesas das peças: confira a posição e o perfil delas")
    return g, lugar, p, auto


# --- da montagem ao modelo ----------------------------------------------------------------------------------------------
def _sigla(nome: str, usadas: set[str]) -> str:
    puro = nome.removeprefix("Outro lado: ")
    sigla = next((s for n, s in SIGLAS if puro.startswith(n)), "CH")
    k = 1
    while (chave := f"{sigla}{k if sigla != 'CH' or k > 1 else ''}") in usadas:
        k += 1
    usadas.add(chave)
    return chave


def _aparar(x: mef.Peca, g: mef.Ligacao, regiao, origem, u, v):
    """A mesa da mísula chega inclinada à chapa e à mesa da viga: acaba onde a primeira quina dela encosta, e não com o meio da espessura."""
    from shapely.geometry import box
    if "Mísula, mesa" not in x.nome:
        return regiao
    longo = u if abs(float(u[1])) < 0.5 else v
    n = np.cross(u, v)
    lo, hi = regiao.bounds[0 if longo is u else 1], regiao.bounds[2 if longo is u else 3]
    tira = [0.0, 0.0]
    for s in (s for s in g.soldas if s.de == x.nome and abs(float(_uni(s.b - s.a)[1])) > 0.99):
        contra = g.peca(s.na).normal
        c = 1000 * float((s.a - origem) @ longo)
        k = 0 if abs(c - lo) < abs(c - hi) else 1
        tira[k] = max(tira[k], x.t * 500 * abs(float(contra @ n)) / max(abs(float(contra @ longo)), 0.05))
    a, b = lo + tira[0], hi - tira[1]
    if b - a < 20.0:
        raise LigacaoInvalida("a mísula é curta demais")
    return regiao.intersection(box(a, -1e5, b, 1e5) if longo is u else box(-1e5, a, 1e5, b))


def _chapa(f: Feito, chave: str, x: mef.Peca, g: mef.Ligacao, lugar: _Lugar, aco: str) -> tuple:
    """(origem, u, v, contorno em mm) no sistema da montagem."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    n = x.normal
    # v sobe e u corre deitado, para a chapa sair no desenho como se vê
    v = Z_ - float(Z_ @ n) * n
    v = _uni(v) if np.linalg.norm(v) > 0.3 else _uni(X_ - float(X_ @ n) * n)
    u = np.cross(v, n)
    origem = np.mean(np.vstack(x.poligonos), axis=0)
    plano = lambda p: [tuple(1000 * float((q - origem) @ e) for e in (u, v)) for q in p]  # noqa: E731
    regiao = unary_union([Polygon(plano(p)).buffer(0) for p in x.poligonos]).buffer(0.001, join_style=2).buffer(-0.001, join_style=2)
    regiao = _aparar(x, g, regiao, origem, u, v)
    if regiao.geom_type != "Polygon" or regiao.interiors:
        raise LigacaoInvalida(f"a peça «{x.nome}» não sai de uma chapa só")
    contorno = [(round(a, 3), round(b, 3)) for a, b in regiao.simplify(0.01).exterior.coords[:-1]]
    if Polygon(contorno).exterior.is_ccw is False:
        contorno.reverse()
    f.chapa(chave, lugar.ponto(origem), lugar.E @ u, lugar.E @ v, contorno, 1000 * x.t, aco)
    return origem, u, v, contorno


def _cortar(obra: _Obra, f: Feito, r: _Reta, g: mef.Ligacao, nome: str, porta: bool, lugar: _Lugar) -> None:
    """A peça acaba no plano em que a alma dela acaba na montagem."""
    alma = next(x for x in g.pecas if x.barra == nome and x.nome.endswith(" alma")).poligonos[0]
    p, q = (lugar.ponto(alma[k]) for k in ((2, 3) if porta else (0, 3)))
    centro = lugar.ponto(alma.mean(0))
    n = _uni(np.cross(q - p, lugar.E[:, 1]))
    n = n if float(n @ (centro - p)) < 0 else -n
    cos = float(-n @ r.u)
    a = r.perto + float((p - r.perto) @ n) / float(r.u @ n) * r.u
    falta = float((r.perto - a) @ r.u)
    onde = obra.nome(r.ident)
    if falta > ESTICA - 0.05:
        raise LigacaoInvalida(f"a ponta de {onde} está a {1000 * falta:.0f} mm do corte: leve-a até o nó")
    if falta > ALCANCE - 0.05 and obra.tipo(r.ident) == ps.VIGA:
        raise LigacaoInvalida(f"{onde} está a {1000 * falta:.0f} mm do corte: leve a ponta dela até o nó")
    if falta < -2.0:
        raise LigacaoInvalida(f"{onde} passa {-falta:.1f} m do nó: divida a peça nele".replace(".", ","))
    tipo = obra.tipo(r.ident)
    torto = tipo == ps.PILAR and cos < 0.99999 or tipo == ps.VIGA and abs(r.u[2]) < 1e-6 and abs(n[2]) > 1e-4
    if torto:
        raise LigacaoInvalida(f"{onde} acaba num corte inclinado, que o {'pilar' if tipo == ps.PILAR else 'lançamento de viga'} não tem: "
                              "lance a peça como barra ou mude a posição da chapa ou da ponta")
    f.cortar(r.ident, a, r.perto - 0.005 * r.u if falta < 0 else a - 0.005 * r.u, n)


def _soldas(f: Feito, g: mef.Ligacao, chaves: dict[str, str], ids: dict[str, str], v: dict, soldada: bool, s: str) -> None:
    """Um cordão do modelo por peça que encosta em outra, com a perna do maior filete entre as duas; as iguais na mesma peça vão juntas."""
    de_cada: dict[tuple, dict] = {}
    for w in g.soldas:
        a, b = (ids.get(g.peca(k).barra) or chaves[k] for k in (w.de, w.na))
        if a in ids.values() and b not in ids.values() or a in ids.values() and b in ids.values() and w.na.startswith(PILAR):
            principal, outra = a, b
        elif b in ids.values():
            principal, outra = b, a
        else:
            principal, outra = sorted((a, b), key=lambda c: (not c.startswith("CH"), not c.startswith("MM"), c))
        x = de_cada.setdefault((principal, outra), {"perna": 0.0, "duas": False})
        x["perna"] = max(x["perna"], round(w.perna, 1))
    grupos: dict[tuple, list[str]] = {}
    for (principal, outra), x in de_cada.items():
        duas = principal in ids.values() and outra in ids.values()
        # na união soldada, a chapa vai de fábrica na primeira barra e a segunda se solda na obra
        na_obra = duas or soldada and outra.startswith("CH") and principal != next(iter(ids.values()))
        grupos.setdefault((principal, x["perna"], ps.OBRA if na_obra else ps.FABRICA, ps.CONTORNO if duas or outra.startswith("CH") else ps.DOIS_LADOS), []).append(outra)
    for k, ((principal, perna, uniao, lados), outras) in enumerate(grupos.items(), 1):
        f.soldar(f"S{k}{s}", principal, outras, {**v, "perna": perna, "lados": lados}, uniao)


def fazer(obra: _Obra, v: dict, f: Feito) -> None:
    ia, ib = obra.x.pecas[:2]
    tipo = obra.x.tipo
    if tipo == lm.JOELHO and abs(float(_uni(np.subtract(*_eixo(obra.de[ia][0])))[2])) > abs(float(_uni(np.subtract(*_eixo(obra.de[ib][0])))[2])):
        ia, ib = ib, ia
    for k, (a, b) in enumerate(_achar(obra, ia, ib)):
        s = "" if k == 0 else f"-{k + 1}"
        g, lugar, p, auto = _montar(v, tipo, a, b)
        f.auto.update(auto)
        usadas: set[str] = set()
        chaves, vistas = {}, {}
        for x in g.pecas:
            if x.grupo == mef.CHAPA:
                chaves[x.nome] = _sigla(x.nome, usadas) + s
                vistas[x.nome] = _chapa(f, chaves[x.nome], x, g, lugar, v["aco"])
        _parafusos(f, g, lugar, v, s)
        ids = {VIGA: ia, PILAR if tipo == lm.JOELHO else VIGA + lt.OUTRO: ib}
        _soldas(f, g, chaves, ids, v, not p.portico.parafusada, s)
        _cortes(obra, f, p, g, lugar, a, b)
        if f.vista is None:
            _vista(f, g, p, vistas)


def _parafusos(f: Feito, g: mef.Ligacao, lugar: _Lugar, v: dict, s: str) -> None:
    if not g.parafusos:
        return
    try:
        lugares = [lugar.ponto(mef.pontas_do_parafuso(g, x)[0]) for x in g.parafusos]
    except mef.LigacaoInvalida as erro:
        raise LigacaoInvalida(str(erro)) from None
    f.parafusar(f"PF{s}", lugares, lugar.E @ g.parafusos[0].eixo, {**v, "diametro": f.auto["diametro"]})


def _cortes(obra: _Obra, f: Feito, p: lt.Parametros, g: mef.Ligacao, lugar: _Lugar, a: _Reta, b: _Reta) -> None:
    q = p.portico
    if p.tipo == lt.CUMEEIRA or q.chapa == po.DIAGONAL:
        chegam, porta = ((a, VIGA), (b, PILAR if p.tipo == lt.JOELHO else VIGA + lt.OUTRO)), None
    elif q.chapa == po.HORIZONTAL:
        chegam, porta = ((b, PILAR),), (a, VIGA)
    else:
        chegam, porta = ((a, VIGA),), (b, PILAR)
    for r, nome in chegam:
        _cortar(obra, f, r, g, nome, False, lugar)
    if porta is None:
        return
    if q.fim != po.CONTINUA:
        _cortar(obra, f, porta[0], g, porta[1], True, lugar)
    elif not porta[0].continua:
        raise LigacaoInvalida(f"{obra.nome(porta[0].ident)} acaba no nó e não pode continuar para cima: suba a ponta dela ou termine-a reta")


def _vista(f: Feito, g: mef.Ligacao, p: lt.Parametros, vistas: dict) -> None:
    """A chapa de ligação de frente; sem ela, a alma da viga e o que se solda nela."""
    nome = next((n for n in vistas if n.startswith(("Chapa de topo", "Chapa do canto"))), None)
    if nome is None:
        return
    origem, u, v, contorno = vistas[nome]
    no_plano = lambda q: (1000 * float((q - origem) @ u), 1000 * float((q - origem) @ v))  # noqa: E731
    furos = [(*no_plano(x.centro), x.d + x.folga) for x in g.parafusos]
    _conferir_furos(f, contorno, furos, g.parafusos[0].d) if furos else None
    perfis = []
    for x in g.pecas:                                        # as mesas e almas que chegam nesta chapa
        if x.grupo == mef.CHAPA and "Mísula" not in x.nome:
            continue
        pontos = np.vstack(x.poligonos)
        perto = pontos[np.abs((pontos - origem) @ np.cross(u, v)) < g.peca(nome).t / 2 + 0.0006]
        if len(perto) < 2:
            continue
        c = np.array([no_plano(q) for q in perto])
        (x0, y0), (x1, y1) = c.min(0), c.max(0)
        t = 500 * x.t
        perfis.append([(x0 - t, y0), (x1 + t, y0), (x1 + t, y1), (x0 - t, y1)] if x1 - x0 < y1 - y0 else [(x0, y0 - t), (x1, y0 - t), (x1, y1 + t), (x0, y1 + t)])
    f.vista = Vista(contorno, furos, perfis, "Chapa de ligação, vista da viga")
