"""As macros de joelho e de cumeeira de pórtico no 3D (AS.4h), com perfil de altura constante ou variável. Sem Qt.

A ligação é a mesma da calculadora: `aco.ligacao_portico` sugere as medidas e monta as peças num sistema próprio. Aqui se leem do modelo as mesas das
duas barras, monta-se a ligação com o ângulo, a altura e a inclinação delas no nó e leva-se o resultado ao lugar, com as mesas de fora por referência.
As quatro mesas montadas têm de cair em cima das do modelo; senão a macro recusa.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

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
DE_NIVEL = 0.02                                             # seno, da viga que não é de pórtico inclinado
NA_PONTA = 0.60                                             # m, da ponta da viga ao nó
BISEL_MINIMO = 1.0                                          # graus: abaixo disto a ponta no esquadro já encosta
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
    espessuras: tuple[float, float]                         # m, das duas mesas, a de cima do cadastro primeiro
    continua: bool = False                                  # a peça passa do nó

    def _ordem(self, para: np.ndarray) -> list[int]:
        return sorted((0, 1), key=lambda k: -float(self.mesas[k][2] @ para))

    def fora(self, para: np.ndarray) -> tuple:
        """A mesa do lado de `para`, no plano do meio da espessura, e a outra."""
        return tuple((p - self.espessuras[k] / 2 * n, d, n) for k in self._ordem(para) for p, d, n in (self.mesas[k],))

    def face(self, para: np.ndarray) -> tuple:
        """A mesa do lado de `para`, na face de fora dela."""
        return self.mesas[self._ordem(para)[0]]

    def trocada(self, para: np.ndarray) -> bool:
        """Se é a mesa de baixo do cadastro que fica do lado de `para`, num perfil de mesas diferentes."""
        return bool(pf.perfil(self.nome).mesas) and self._ordem(para)[0] == 1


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
    return _Reta(ident, q.nome, comeco if na_primeira else fim, k * d, mesas, tuple(e / 1000 for _b, e in pf.mesas_do_i(p)), continua)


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
        h = float((a - b) @ n) - float((pe - b) @ da) / float(db @ da) * float(db @ n) + sum(r.espessuras) / 2
    if not medidas:
        return lt.Barra(nome, na_altura(r.nome, 0.5), aco), h
    ponta = 0 if (medidas[1] - medidas[0]) * cone >= 0 else 1
    comprimento = abs(medidas[1] - medidas[0]) / 1000 / abs(cone) if abs(cone) > 1e-9 else 1e9
    return lt.Barra(nome, replace(na_altura(r.nome, float(ponta)), h=h), aco, ponta, comprimento), h


def _medidas(v: dict, tipo: str, viga: lt.Barra, pilar: lt.Barra | None, angulos: tuple[float, float], continua: bool, auto: dict,
             mesa_de_baixo: bool = False) -> lt.Parametros:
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
    p = po.sugerir(lt.JOELHO if tipo == lm.JOELHO else lt.CUMEEIRA, viga, pilar, q, mesa_de_baixo)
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
              ("misula_tw", q, "misula_tw"), ("t_tampa", q, "tampa"), ("t_nervura", q, "nervura"), ("t_enrijecer_viga", q, "enrijecedor_viga"), ("t_enrijecedor", p, "enrijecedores"), ("t_diagonal", q, "diagonal")):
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
    baixo, cima = (1000 * z for z in _limites(p))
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
    auto["diametro"] = diametro
    p.furos.posicoes = [(y, z) for z in zs for y in ys]
    _filas_em(auto, zs, cima)


def _filas_em(auto: dict, zs: list[float], cima: float) -> None:
    """`zs`: de cima para baixo."""
    auto.update(linhas=len(zs), borda=cima - zs[0])
    if len(zs) > 1:
        auto["passos"] = "; ".join(f"{a - b:.0f}" for a, b in zip(zs, zs[1:]))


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
    for r, para in ((a, fora_a[0][2]), *(((b, fora_b[0][2]),) if tipo == lm.CUMEEIRA else ())):
        if r.trocada(para):
            raise LigacaoInvalida(f"a viga de {r.nome} está virada, com a mesa de baixo do cadastro para fora: gire-a 180° ou use o perfil com as mesas trocadas")
    lugar = _Lugar(np.column_stack([X, np.cross(Z, X), Z]))
    alturas, nomes = [None, None], (VIGA, PILAR if tipo == lm.JOELHO else VIGA + lt.OUTRO)
    for _ in range(30):
        viga, alturas[0] = _no_nome(a, VIGA, *fora_a, alturas[0])
        pilar = None
        if tipo == lm.JOELHO:
            pilar, alturas[1] = _no_nome(b, PILAR, *fora_b, alturas[1])
        auto: dict = {}
        try:
            p = _medidas(v, tipo, viga, pilar, angulos, b.continua, auto, tipo == lm.JOELHO and b.trocada(-fora_b[0][2]))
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


# --- viga dos dois lados do pilar (AS.4k, D-3697) -----------------------------------------------------------------------------
MESMO_PAINEL = 0.75                                         # m, entre as vigas que dividem o painel da alma do pilar, em qualquer altura
DO_PILAR = ("fim", "sobra_pilar", "tampa", "t_tampa")       # o que é um só, com viga dos dois lados
DOS_FUROS = ("sobra_cima", "sobra_baixo", "linhas", "passos", "borda")


def _no_topo(a: _Reta, b: _Reta) -> np.ndarray:
    """Onde a face de cima da viga encontra a face do pilar em que ela chega."""
    (p, d, _n), (q, e, _m) = a.face(-b.u), b.face(a.u)
    return _cruzam(p, d, q, e)


def desnivel(no: tuple[_Reta, _Reta], outro: tuple[_Reta, _Reta]) -> float:
    """mm, do topo da outra viga ao desta, ao longo da mesa do pilar em que a outra chega: como a calculadora o conta."""
    a, b = no
    return 1000 * float((_no_topo(*no) - _no_topo(*outro)) @ -b.fora(-a.u)[0][1])


def _opostos(no: tuple[_Reta, _Reta], outro: tuple[_Reta, _Reta]) -> bool:
    (a, b), (c, d) = no, outro
    return float(a.u[:2] @ c.u[:2]) < -0.9 * float(np.linalg.norm(a.u[:2]) * np.linalg.norm(c.u[:2])) and math.dist(_no_topo(a, b)[:2], _no_topo(c, d)[:2]) < 2.0 \
        and abs(float(_no_topo(a, b)[2] - _no_topo(c, d)[2])) < MESMO_PAINEL


def torto(no: tuple[_Reta, _Reta]) -> float:
    """O que falta para a mesa de trás do pilar estar a prumo: é nela que a conta se apoia."""
    a, b = no
    return round(1.0 - abs(float(b.fora(-a.u)[0][1][2])), 7)


def _do_outro_lado(edificio, ligacoes, ib: str, no: tuple[_Reta, _Reta], menos=()) -> list:
    """[(a ligação, as peças dela)] dos joelhos de `ligacoes` que chegam ao pilar `ib` do outro lado deste nó, no mesmo trecho."""
    achadas = []
    for y in ligacoes:
        if y.tipo != lm.JOELHO or y.id in menos or ib not in y.pecas[:2]:
            continue
        try:
            achadas += [(y, par) for par in _achar(_Obra(edificio, y), next(i for i in y.pecas[:2] if i != ib), ib) if _opostos(no, par)]
        except LigacaoInvalida:
            continue
    return achadas


def _vizinha(obra: _Obra, ia: str, ib: str, no: tuple[_Reta, _Reta]):
    """(a ligação, as peças dela) do joelho do outro lado do mesmo pilar; nada quando ele não há ou não coube."""
    vivas = [y for y in obra.e.ligacoes_metalicas if not y.problema and ia not in y.pecas[:2]]
    achadas = _do_outro_lado(obra.e, vivas, ib, no, (obra.x.id,))
    if not achadas:
        return None
    y, par = achadas[0]
    if len(achadas) > 1 or _do_outro_lado(obra.e, vivas, ib, par, (obra.x.id, y.id)):
        raise LigacaoInvalida(f"{obra.nome(ib)} recebe mais de duas vigas neste trecho, e a conta do joelho vale para uma de cada lado")
    return y, par


def opostos(edificio, x: lm.LigacaoMetalica, outros) -> list[lm.LigacaoMetalica]:
    """Dos joelhos em `outros`, os que dividem com `x` o painel do pilar: chegam a ele do outro lado, no mesmo trecho."""
    try:
        obra = _Obra(edificio, x)
        ia, ib = _viga_e_pilar(obra)
        lados = [y for no in _achar(obra, ia, ib) for y, _par in _do_outro_lado(edificio, [y for y in outros if ia not in y.pecas[:2]], ib, no, (x.id,))]
    except LigacaoInvalida:
        return []
    return list({y.id: y for y in lados}.values())


def _montar_os_dois(v: dict, v2: dict, no: tuple[_Reta, _Reta], outro: tuple[_Reta, _Reta]) -> tuple[mef.Ligacao, _Lugar, lt.Parametros, dict, dict]:
    """As duas vigas na mesma montagem, no lugar da primeira, que é a que diz como o pilar acaba."""
    if any(x["posicao_chapa"] != lm.EM_PE for x in (v, v2)):
        raise LigacaoInvalida("com viga dos dois lados do pilar, a chapa de ligação fica em pé, na mesa dele, nas duas")
    if v2.get("diagonal"):
        raise LigacaoInvalida("com viga dos dois lados, o pilar leva uma diagonal só: tire a de um dos joelhos")
    v2 = {**v2, **{k: v[k] for k in DO_PILAR}}
    _g, lugar, p, auto = _montar(v, lm.JOELHO, *no)
    _g, _lugar, p2, auto2 = _montar(v2, lm.JOELHO, *outro)
    try:
        p = po.juntar(p, p2, desnivel(no, outro))
        livres = [not any(x[k] for k in DOS_FUROS) for x in (v, v2)]
        po.livrar_dos_enrijecedores(p, *livres)
        g = lt.montar(p)
    except mef.LigacaoInvalida as erro:
        raise LigacaoInvalida(str(erro)) from None
    for q, x, livre in ((p, auto, livres[0]), (replace(po.do_outro_lado(p).p, furos=p.outra.furos), auto2, livres[1])):
        if livre and q.portico.parafusada:
            _filas_em(x, sorted({z for _y, z in q.furos.posicoes}, reverse=True), 1000 * _limites(q)[1])
            x.update(sobra_cima=q.sobra_sup, sobra_baixo=q.sobra_inf)
    a, b = outro
    mesas = sorted(_mesas_montadas(g, VIGA + lt.OUTRO), key=lambda x: float(np.vstack([lugar.ponto(q) for q in np.vstack(x.poligonos)]).mean(0) @ b.u))
    if max(float(np.linalg.norm(_longe(q, m))) for x, m in zip(mesas, a.fora(-b.u)) for q in _linha(x, lugar)) > ENCAIXE:
        raise LigacaoInvalida("a ligação montada não acompanha as mesas da viga do outro lado: confira a posição e o perfil dela")
    return g, lugar, p, auto, auto2


# --- o nó, para a calculadora (AS.4i) -------------------------------------------------------------------------------------
IGUAIS = {"angulo": 0.1, "altura": 2.0, "cone": 0.001, "medida": 0.06, "furo": 2.0}          # graus, mm e m/m: diferença que não é diferença


@dataclass(frozen=True)
class Medidas:
    """O que a calculadora precisa saber do modelo neste nó."""
    viga: lt.Barra
    pilar: lt.Barra | None
    angulo: float                                           # graus
    angulo_outro: float
    distancia: float | None = None                          # mm, da chapa ao lugar de onde vêm os esforços; nada = o mesmo
    continua: bool = False                                  # o pilar segue acima da viga
    mesa_de_baixo: bool = False                             # do pilar de mesas diferentes, a que recebe a viga

    @classmethod
    def de(cls, p: lt.Parametros) -> "Medidas":
        """As que o detalhe da calculadora usou."""
        q = p.portico
        return cls(p.viga, p.pilar, q.angulo, q.angulo_outro if p.tipo == lt.CUMEEIRA else 0.0, p.distancia,
                   p.tipo == lt.JOELHO and q.chapa == po.VERTICAL and q.fim == po.CONTINUA, p.mesa_de_baixo)

    def difere(self, outra: "Medidas") -> str:
        """O que não é igual, com o valor daqui e o de lá; vazio quando nada."""
        for nome, a, b in (("inclinação da viga", self.angulo, outra.angulo), ("inclinação da outra viga", self.angulo_outro, outra.angulo_outro)):
            if abs(a - b) > IGUAIS["angulo"]:
                return f"a {nome} no nó é {_n(a, 1)}°, e o cálculo usou {_n(b, 1)}°"
        for nome, a, b in (("da viga", self.viga, outra.viga), ("do pilar", self.pilar, outra.pilar)):
            if a is None or b is None:
                continue
            if abs(a.secao.h - b.secao.h) * 1000 > IGUAIS["altura"]:
                return f"a altura {nome} na ligação é {_n(1000 * a.secao.h, 0)} mm, e o cálculo usou {_n(1000 * b.secao.h, 0)} mm"
            if abs(a.cone - b.cone) > IGUAIS["cone"]:
                return f"a mesa de dentro {nome} abre {_n(1000 * a.cone, 0)} mm por metro, e o cálculo usou {_n(1000 * b.cone, 0)}"
        if self.mesa_de_baixo != outra.mesa_de_baixo:
            return "a viga chega à outra mesa do pilar, que é diferente"
        if abs((self.distancia or 0.0) - (outra.distancia or 0.0)) > 5.0:
            return f"os esforços entram a {_n(self.distancia or 0.0, 0)} mm da chapa, e o cálculo usou {_n(outra.distancia or 0.0, 0)} mm"
        if self.continua != outra.continua:
            return "o pilar continua acima da viga, e o cálculo o fez acabar nela" if self.continua else "o pilar acaba na viga, e o cálculo o fez continuar acima dela"
        return ""


def _n(v: float, casas: int) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _canonica(b: lt.Barra | None) -> lt.Barra | None:
    """A altura variável com a maior altura primeiro no nome, qualquer que seja o sentido em que a peça foi lançada."""
    m = pf.medidas_do_variavel(b.secao.nome) if b is not None else ()
    if not m:
        return b
    maior = pf.nome_variavel(max(m[:2]), min(m[:2]), *m[2:])
    ponta = b.ponta if maior == b.secao.nome else 1 - b.ponta
    return replace(b, secao=replace(b.secao, nome=maior), ponta=ponta, comprimento=round(b.comprimento, 3))


def canonico(nome: str) -> str:
    m = pf.medidas_do_variavel(nome)
    return pf.nome_variavel(max(m[:2]), min(m[:2]), *m[2:]) if m else nome


@dataclass(eq=False)
class No:
    """Um joelho ou uma cumeeira do modelo, com ou sem ligação: as duas peças onde se encontram."""
    tipo: str
    a: _Reta
    b: _Reta
    _feito: dict = field(default_factory=dict)              # o que já se montou, dividido com os nós iguais a este

    @property
    def forma(self) -> tuple:
        """Igual nos nós que só diferem pelo lugar e pelo sentido: as distâncias e os ângulos entre tudo o que a montagem lê."""
        o, v = self.a.perto, []
        for r in (self.a, self.b):
            v += [r.perto - o, r.u] + [x for p, d, n in r.mesas for x in (p - o - float((p - o) @ d) * d, d, n)]
        m = np.array(v)
        return (self.tipo, self.a.nome, self.b.nome, self.b.continua, *(np.round(m @ m.T, 6) + 0.0)[np.triu_indices(len(m))])

    def virado(self) -> "No":
        return No(self.tipo, self.b, self.a)

    @property
    def fora(self) -> tuple:
        """(ponto, direção para dentro da viga, normal para fora do pórtico) da mesa de fora da viga."""
        if self.tipo == lm.JOELHO:
            return self.a.fora(-self.b.u)[0]
        Y = _uni(np.cross(self.a.mesas[0][2], self.a.u))
        return self.a.fora(np.array([0.0, 0.0, 1.0]) - Y[2] * Y)[0]

    @property
    def torto(self) -> float:
        return torto((self.a, self.b))

    def desnivel(self, outro: "No") -> float:
        """No joelho, mm do topo da viga de `outro`, do outro lado do pilar, ao desta."""
        return desnivel((self.a, self.b), (outro.a, outro.b))

    @property
    def esforcos_em(self) -> np.ndarray:
        """No eixo da viga: na face de dentro do pilar ou, na cumeeira, no encontro das duas."""
        a, b = self.a, self.b
        p, n = b.face(a.u)[::2] if self.tipo == lm.JOELHO else ((a.perto + b.perto) / 2, _uni(a.u - b.u))
        return a.perto + float((p - a.perto) @ n) / float(a.u @ n) * a.u

    def _chapa(self, chapa: str) -> str:
        return next(k for k, c in CHAPAS.items() if c == chapa and (k in (lm.NA_BISSETRIZ, lm.A_PRUMO)) is (self.tipo == lm.CUMEEIRA))

    def medidas(self, chapa: str = "") -> Medidas:
        """`chapa`: a posição dela na calculadora; a altura do perfil variável na ligação e o lugar dos esforços dependem dela."""
        chapa = chapa or (po.VERTICAL if self.tipo == lm.JOELHO else po.DIAGONAL)
        if chapa not in self._feito:
            # só as barras interessam: sem parafusos, mísula nem enrijecedores, a montagem não recusa por falta de lugar
            v = {**lm.padroes(self.tipo), "posicao_chapa": self._chapa(chapa), "uniao": lm.SOLDADA, **({"enrijecer": False, "tampa": False} if self.tipo == lm.JOELHO else {})}
            g, lugar, p, _auto = _montar(v, self.tipo, self.a, self.b)
            distancia = None
            if self.tipo == lm.JOELHO and chapa == po.DIAGONAL:
                onde = next(lugar.ponto(x.aplicacao) for x in g.extremos if x.barra == VIGA)
                distancia = round(1000 * float((self.esforcos_em - onde) @ self.fora[1]), 1)
            self._feito[chapa] = Medidas(_canonica(p.viga), _canonica(p.pilar), round(p.portico.angulo, 4), round(p.portico.angulo_outro, 4), distancia,
                                         self.tipo == lm.JOELHO and self.b.continua, p.mesa_de_baixo)
        return self._feito[chapa]

    def partida(self) -> lt.Parametros:
        """O detalhe de partida da calculadora: o que a macro faria sozinha. A viga de altura constante leva mísula no joelho; a variável já cresce até ele."""
        com_misula = self.tipo == lm.JOELHO and not pf.medidas_do_variavel(self.a.nome)
        p = _montar({**lm.padroes(self.tipo), "misula": lm.MISULA_EMBAIXO if com_misula else lm.SEM_MISULA}, self.tipo, self.a, self.b)[2]
        return self.acertar(p)

    def acertar(self, p: lt.Parametros) -> lt.Parametros:
        """`p` com os ângulos, as alturas e o lugar dos esforços do modelo; ele mesmo, quando já são esses."""
        m = self.medidas(p.portico.chapa)
        if (p.viga.secao.nome, p.pilar and p.pilar.secao.nome) == (m.viga.secao.nome, m.pilar and m.pilar.secao.nome) and not m.difere(Medidas.de(p)):
            return p
        barra = lambda daqui, dela: replace(daqui, nome=dela.nome, aco=dela.aco) if dela is not None else None  # noqa: E731
        return replace(p, viga=barra(m.viga, p.viga), pilar=barra(m.pilar, p.pilar), distancia=m.distancia, mesa_de_baixo=m.mesa_de_baixo,
                       portico=replace(p.portico, angulo=m.angulo, angulo_outro=m.angulo_outro))

    def confere(self, p: lt.Parametros, v: dict) -> str:
        """Monta a macro com os parâmetros `v` neste nó e compara com o detalhe calculado `p`: o que sairia diferente; vazio quando é o mesmo."""
        chave = repr((replace(p, casos={}), sorted(v.items())))
        if chave not in self._feito:
            self._feito[chave] = self._confere(p, v)
        return self._feito[chave]

    def _confere(self, p: lt.Parametros, v: dict) -> str:
        if difere := self.medidas(p.portico.chapa).difere(Medidas.de(p)):
            return difere
        try:
            m = _montar({**lm.padroes(self.tipo), **v}, self.tipo, self.a, self.b)[2]
        except LigacaoInvalida as erro:
            return str(erro)
        q, r = p.portico, m.portico
        if (q.chapa, q.parafusada, q.misula) != (r.chapa, r.parafusada, r.misula) or q.misula != po.NENHUMA and q.misula_lado != r.misula_lado or \
                self.tipo == lm.JOELHO and q.chapa != po.DIAGONAL and q.fim != r.fim:
            return "a posição da chapa, a união, a mísula ou a ponta do pilar sairia outra no 3D"
        campos = [("a espessura da chapa", p.t_chapa, m.t_chapa), ("a sobra lateral da chapa", p.sobra_lat, m.sobra_lat), ("a solda das mesas", p.solda_mesa, m.solda_mesa),
                  ("a solda da alma", p.solda_alma, m.solda_alma), ("a nervura", q.nervura, r.nervura)]
        if q.misula != po.NENHUMA:
            campos += [(f"a mísula ({n})", getattr(q, c), getattr(r, c)) for n, c in (
                ("altura", "misula_h"), ("comprimento", "misula_l"), ("largura", "misula_b"), ("espessura da mesa", "misula_tf"), ("espessura da alma", "misula_tw"),
                ("enrijecedores da viga", "enrijecedor_viga"))]
        if self.tipo == lm.JOELHO and q.chapa != po.DIAGONAL:
            campos += [("os enrijecedores", p.enrijecedores, m.enrijecedores), ("a diagonal", q.diagonal, r.diagonal)]
            if q.fim != po.CONTINUA:
                campos += [("a chapa de fechamento", q.tampa, r.tampa)] + ([("a ponta do pilar", q.sobra_pilar, r.sobra_pilar)] if q.fim == po.RETO else [])
        if q.parafusada:
            campos += [("a sobra de cima da chapa", p.sobra_sup, m.sobra_sup), ("a sobra de baixo da chapa", p.sobra_inf, m.sobra_inf), ("o parafuso", p.furos.d, m.furos.d)]
        for nome, a, b in campos:
            if abs(a - b) > IGUAIS["medida"]:
                return f"{nome} sairia com {_n(b, 1)} mm no 3D, e o cálculo tem {_n(a, 1)} mm"
        if q.parafusada:
            if p.furos.classe != m.furos.classe or len(p.furos.posicoes) != len(m.furos.posicoes):
                return "os parafusos sairiam outros no 3D"
            de_cima = [sorted((round(y, 1), topo - z) for y, z in x.furos.posicoes) for x in (p, m) for topo in (1000 * _limites(x)[1],)]
            altura = [1000 * (c - b) for b, c in (_limites(p), _limites(m))]
            if abs(altura[0] - altura[1]) > IGUAIS["furo"] or any(max(abs(a - c), abs(b - d)) > IGUAIS["furo"] for (a, b), (c, d) in zip(*de_cima)):
                return "os furos sairiam fora do lugar calculado"
        return ""


def chegam(p: lt.Parametros) -> list:
    """As barras cortadas na chapa, no sistema dela: uma ou, na diagonal e na cumeeira, as duas."""
    return [po.barra_na_chapa(p), *([po.outra_na_chapa(p)] if p.tipo == lt.CUMEEIRA or p.portico.chapa == po.DIAGONAL else [])]


def _limites(p: lt.Parametros) -> tuple[float, float]:
    return po.limites_da_chapa(p, *chegam(p))


def pode_ser_de_quadro(prismas) -> bool:
    """Se a peça é uma viga inclinada ou tem altura variável: sem nenhuma, o encontro é das outras ligações."""
    q = prismas[0]
    return DE_NIVEL < abs(float(q.R[2, 0])) < math.sin(EM_PE) or bool(pf.medidas_do_variavel(q.nome))


def nos(edificio, i: str, j: str, todas=None) -> list[No]:
    """Os joelhos ou as cumeeiras das duas peças, em que a viga é a primeira; vazio quando o encontro é de outra ligação ou de nenhuma."""
    todas = ps.pecas(edificio) if todas is None else todas
    if any(p.forma != "I" for p in (pf.perfil(ps.perfis_da_peca(*todas[k])[0]) for k in (i, j))):
        return []
    try:
        obra = _Obra(edificio, lm.LigacaoMetalica(tipo=lm.JOELHO, pecas=[i, j]))
        eixos = {k: _uni(np.subtract(*_eixo(obra.de[k][0]))) for k in (i, j)}
        em_pe = {k: abs(float(eixos[k][2])) > math.sin(EM_PE) for k in (i, j)}
        if all(em_pe.values()):
            return []
        i, j = (j, i) if em_pe[i] else (i, j)
        variavel = any(pf.medidas_do_variavel(obra.de[k][0].nome) for k in (i, j))
        if not variavel and all(abs(float(eixos[k][2])) < DE_NIVEL for k in (i, j) if not em_pe[k]):
            return []                                       # a viga de nível, de altura constante, é da chapa de topo e das emendas
        achados = _achar(obra, i, j)
    except LigacaoInvalida:
        return []
    tipo = lm.JOELHO if em_pe[j] else lm.CUMEEIRA
    chega = lambda r, no: abs(float((r.perto - no) @ r.u)) < NA_PONTA and not r.continua  # noqa: E731
    saida = []
    for a, b in achados:
        no = _cruzam(a.perto, a.u, b.perto, b.u) if np.linalg.norm(np.cross(a.u, b.u)) > math.sin(QUEBRA_MINIMA) else (a.perto + b.perto) / 2
        if chega(a, no) and (tipo == lm.JOELHO or chega(b, no) and float(a.u @ b.u) < 0):
            saida.append(No(tipo, a, b))
    return saida


# --- da montagem ao modelo ----------------------------------------------------------------------------------------------
def _sigla(nome: str, usadas: set[str]) -> str:
    puro = nome.removeprefix("Outro lado: ")
    sigla = next((s for n, s in SIGLAS if puro.startswith(n)), "CH")
    k = 1
    while (chave := f"{sigla}{k if sigla != 'CH' or k > 1 else ''}") in usadas:
        k += 1
    usadas.add(chave)
    return chave


def _aparar(x: mef.Peca, g: mef.Ligacao, regiao, origem, u, v, em_bisel: bool):
    """(a região, os biséis). A mesa da mísula chega inclinada à chapa e à mesa da viga: acaba onde a primeira quina dela encosta, e não com o meio da espessura.
    `em_bisel`: junto do apoio, segue até ele e acaba rente à face. Cada bisel: (eixo, mm no eixo, graus) do lado que o leva."""
    from shapely.geometry import box
    if "Mísula, mesa" not in x.nome:
        return regiao, []
    longo = u if abs(float(u[1])) < 0.5 else v
    n = np.cross(u, v)
    lo, hi = regiao.bounds[0 if longo is u else 1], regiao.bounds[2 if longo is u else 3]
    tira, biseis = [0.0, 0.0], {}
    for s in (s for s in g.soldas if s.de == x.nome and abs(float(_uni(s.b - s.a)[1])) > 0.99):
        contra = g.peca(s.na).normal
        c = 1000 * float((s.a - origem) @ longo)
        k = 0 if abs(c - lo) < abs(c - hi) else 1
        if em_bisel and ", na chapa" in s.nome:
            tangente = -float(contra @ n) / float(contra @ longo) * (1 if k else -1)
            if math.tan(math.radians(BISEL_MINIMO)) < abs(tangente) <= 1.0:
                biseis[k] = (0 if longo is u else 1, (lo, hi)[k], math.degrees(math.atan(tangente)))
                continue
        tira[k] = max(tira[k], x.t * 500 * abs(float(contra @ n)) / max(abs(float(contra @ longo)), 0.05))
    a, b = lo + tira[0], hi - tira[1]
    if b - a < 20.0:
        raise LigacaoInvalida("a mísula é curta demais")
    return regiao.intersection(box(a, -1e5, b, 1e5) if longo is u else box(-1e5, a, 1e5, b)), list(biseis.values())


def _chapa(f: Feito, chave: str, x: mef.Peca, g: mef.Ligacao, lugar: _Lugar, aco: str, em_bisel: bool = False, chanfro: float = 0.0) -> tuple:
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
    regiao, biseis = _aparar(x, g, regiao, origem, u, v, em_bisel)
    if em_bisel and "Mísula, mesa" in x.nome and not biseis:
        f.avisar(f"A ponta da mesa da mísula ficou no esquadro: o bisel vai de {BISEL_MINIMO:.0f}° a 45°.")
    if regiao.geom_type != "Polygon" or regiao.interiors:
        raise LigacaoInvalida(f"a peça «{x.nome}» não sai de uma chapa só")
    contorno = [(round(a, 3), round(b, 3)) for a, b in regiao.simplify(0.01).exterior.coords[:-1]]
    if Polygon(contorno).exterior.is_ccw is False:
        contorno.reverse()
    if "Diagonal" in x.nome and chanfro:
        contorno = _livre_da_concordancia(x, g, origem, u, v, contorno, chanfro)
    lados = list(zip(contorno, (*contorno[1:], contorno[0])))
    dos_lados = [(next(k for k, (a, b) in enumerate(lados) if max(abs(a[eixo] - onde), abs(b[eixo] - onde)) < 0.05), round(graus, 6)) for eixo, onde, graus in biseis]
    da_diagonal, passam = _da_diagonal(x, g, origem, u, v, contorno, float(np.cross(u, v) @ n)), {}
    for k, graus in da_diagonal:
        if abs(graus) > ps.BISEL_MAXIMO:                       # o bisel não existe: a ponta fica no esquadro, recuada até só a quina tocar a face
            passam[k] = 500.0 * x.t * math.tan(math.radians(abs(graus)))
    if passam:
        contorno = _recuado(contorno, passam)
        f.avisar(f"A ponta da diagonal ficou no esquadro: o bisel vai até {ps.BISEL_MAXIMO:.0f}°.")
    f.chapa(chave, lugar.ponto(origem), lugar.E @ u, lugar.E @ v, contorno, 1000 * x.t, aco, biseis=dos_lados + [b for b in da_diagonal if b[0] not in passam])
    return origem, u, v, contorno


def _livre_da_concordancia(x: mef.Peca, g: mef.Ligacao, origem, u, v, contorno, chanfro: float) -> list[tuple[float, float]]:
    """O contorno da diagonal com os dois cantos da alma chanfrados como os dos enrijecedores: `chanfro` na largura e, ao longo dela, o que o vale quando medido
    no esquadro da peça em que a ponta chega."""
    pontas = [(1000 * np.array([(p - origem) @ u, (p - origem) @ v]), 1000 * np.array([t @ u, t @ v]), math.atan(2 * float(np.linalg.norm(anda)) / x.t))
              for p, t, anda in mef.biseis(g).get(x.nome, ())]
    da_alma = [abs(float((origem + (a * u + b * v) / 1000)[1])) for a, b in contorno]
    saida, n = [], len(contorno)
    for k, q in enumerate(contorno):
        if da_alma[k] > min(da_alma) + 1e-5:
            saida.append(q)
            continue
        angulo = next((graus for p, t, graus in pontas if abs(float(_uni(t) @ np.array([p[1] - q[1], q[0] - p[0]]))) < 0.05), 0.0)
        corta = []
        for outro in (k - 1, (k + 1) % n):
            na_alma = da_alma[outro] <= min(da_alma) + 1e-5
            corta.append(tuple(round(float(c), 3) for c in np.array(q) + (chanfro / math.cos(angulo) if na_alma else chanfro) * _uni(np.subtract(contorno[outro], q))))
        saida += corta
    return saida


def _recuado(contorno, quanto: dict[int, float]) -> list[tuple[float, float]]:
    """O contorno, no sentido anti-horário, com cada lado de `quanto` (lado: mm) andado para dentro."""
    saida = [np.array(q, float) for q in contorno]
    for k, r in quanto.items():
        d = _uni(np.subtract(contorno[(k + 1) % len(contorno)], contorno[k]))
        for i in (k, (k + 1) % len(contorno)):
            saida[i] += r * np.array([-d[1], d[0]])
    return [tuple(round(float(c), 3) for c in q) for q in saida]


def _da_diagonal(x: mef.Peca, g: mef.Ligacao, origem, u, v, contorno, frente: float) -> list[tuple[int, float]]:
    """[(lado, graus)] da chapa que chega inclinada a outras, como a diagonal do painel: cada borda dela em bisel, rente à face em que se solda."""
    if "Diagonal" not in x.nome:
        return []
    saida = []
    for p, t, anda in mef.biseis(g).get(x.nome, ()):
        p, t, anda = (1000 * np.array([(q - origem) @ u, (q - origem) @ v]) for q in (p, p + t, p + anda))
        t, anda = _uni(t - p), anda - p
        for k, (a, b) in enumerate(zip(contorno, (*contorno[1:], contorno[0]))):
            a, d = np.array(a), np.subtract(b, a)
            c = float(np.hypot(*d))
            fora = np.array([d[1], -d[0]]) / c                 # o contorno vai no sentido anti-horário
            if abs(float(t @ fora)) < 1e-3 and abs(float((p - a) @ fora)) < 0.05:
                saida.append((k, round(math.degrees(math.atan(float(anda @ fora) / (500.0 * x.t))) * (1.0 if frente > 0 else -1.0), 6)))
    return saida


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


def _soldas(f: Feito, g: mef.Ligacao, soldas: list, chaves: dict[str, str], ids: dict[str, str], v: dict, soldada: bool, s: str) -> None:
    """Um cordão do modelo por peça que encosta em outra, com a perna do maior filete entre as duas; as iguais na mesma peça vão juntas."""
    de_cada: dict[tuple, dict] = {}
    for w in soldas:
        a, b = (ids.get(g.peca(k).barra) or chaves[k] for k in (w.de, w.na))
        # as pontas da diagonal, em bisel, chegam num ângulo em que o filete não vale; ao longo da alma, ela fica com o filete (D-4353)
        tipo = ps.TOTAL if "Diagonal" in w.de and not w.na.endswith(" alma") else ps.FILETE
        if a in ids.values() and b not in ids.values() or a in ids.values() and b in ids.values() and w.na.startswith(PILAR):
            principal, outra = a, b
        elif b in ids.values():
            principal, outra = b, a
        elif tipo == ps.TOTAL:                               # o símbolo sai na diagonal, e não no enrijecedor
            principal, outra = b, a
        else:
            principal, outra = sorted((a, b), key=lambda c: (not c.startswith("CH"), not c.startswith("MM"), c))
        x = de_cada.setdefault((principal, outra, tipo), {"perna": 0.0})
        x["perna"] = max(x["perna"], round(w.perna, 1)) if tipo == ps.FILETE else 0.0
    grupos: dict[tuple, list[str]] = {}
    for (principal, outra, tipo), x in de_cada.items():
        duas = principal in ids.values() and outra in ids.values()
        # na união soldada, a chapa vai de fábrica na primeira barra e a segunda se solda na obra
        na_obra = duas or soldada and outra.startswith("CH") and principal != next(iter(ids.values()))
        lados = ps.CONTORNO if duas or outra.startswith("CH") else ps.DOIS_LADOS
        grupos.setdefault((principal, tipo, x["perna"], ps.OBRA if na_obra else ps.FABRICA, lados), []).append(outra)
    for k, ((principal, tipo, perna, uniao, lados), outras) in enumerate(grupos.items(), 1):
        f.soldar(f"S{k}{s}", principal, outras, {**v, "solda": tipo, "perna": perna, "lados": lados}, uniao)


def _viga_e_pilar(obra: _Obra) -> tuple[str, str]:
    """As duas peças do joelho; o pilar é a mais em pé, qualquer que seja a ordem em que foram escolhidas."""
    ia, ib = obra.x.pecas[:2]
    em_pe = [abs(float(_uni(np.subtract(*_eixo(obra.de[i][0])))[2])) for i in (ia, ib)]
    return (ib, ia) if em_pe[0] > em_pe[1] else (ia, ib)


def fazer(obra: _Obra, v: dict, f: Feito) -> None:
    tipo = obra.x.tipo
    ia, ib = _viga_e_pilar(obra) if tipo == lm.JOELHO else obra.x.pecas[:2]
    for k, (a, b) in enumerate(_achar(obra, ia, ib)):
        s = "" if k == 0 else f"-{k + 1}"
        vizinha = _vizinha(obra, ia, ib, (a, b)) if tipo == lm.JOELHO else None
        sou = VIGA                                          # o nome desta viga na montagem
        if vizinha is None:
            g, lugar, p, auto = _montar(v, tipo, a, b)
        else:
            y, par = vizinha
            dela = {**lm.padroes(tipo), **y.parametros}
            if _manda(obra, v, dela, (a, b), vizinha):
                g, lugar, p, auto, _dela = _montar_os_dois(v, dela, (a, b), par)
            else:
                g, lugar, p, _dela, auto = _montar_os_dois(dela, v, par, (a, b))
                sou = VIGA + lt.OUTRO
                if any(v[c] != dela[c] for c in DO_PILAR):
                    f.avisar(f"o pilar acaba como em {y.nome}, a ligação do outro lado dele")
        f.auto.update(auto)
        minha = lambda nome: vizinha is None or po.e_da_outra(nome) is (sou != VIGA)  # noqa: E731, B023
        usadas: set[str] = set()
        chaves, vistas = {}, {}
        for x in g.pecas:
            if x.grupo == mef.CHAPA and minha(x.nome):
                chaves[x.nome] = _sigla(x.nome, usadas) + s
                vistas[x.nome] = _chapa(f, chaves[x.nome], x, g, lugar, v["aco"], v["misula_bisel"], p.chanfro)
        parafusos = [x for x in g.parafusos if minha(x.pecas[0])]
        _parafusos(f, g, parafusos, lugar, v, s)
        ids = {sou: ia, PILAR if tipo == lm.JOELHO else VIGA + lt.OUTRO: ib}
        _soldas(f, g, [x for x in g.soldas if vizinha is None or x.nome.startswith("Outro lado: ") is (sou != VIGA)], chaves, ids, v, not p.portico.parafusada, s)
        if sou == VIGA:
            _cortes(obra, f, p, g, lugar, a, b)
        else:
            _cortar(obra, f, a, g, sou, False, lugar)
        if f.vista is None:
            _vista(f, g, parafusos, vistas)


def _manda(obra: _Obra, v: dict, dela: dict, no: tuple[_Reta, _Reta], vizinha) -> bool:
    """Se é esta a primeira viga da conta, com as peças do pilar: a que tem a diagonal; senão a que tem a mesa de trás do pilar a prumo; senão a mais antiga."""
    y, par = vizinha
    ordem = [x.id for x in obra.e.ligacoes_metalicas]
    daqui, de_la = ((not w["diagonal"], torto(n), ordem.index(x.id) if x.id in ordem else len(ordem)) for w, n, x in ((v, no, obra.x), (dela, par, y)))
    return daqui < de_la


def _parafusos(f: Feito, g: mef.Ligacao, parafusos: list, lugar: _Lugar, v: dict, s: str) -> None:
    if not parafusos:
        return
    try:
        lugares = [lugar.ponto(mef.pontas_do_parafuso(g, x)[0]) for x in parafusos]
    except mef.LigacaoInvalida as erro:
        raise LigacaoInvalida(str(erro)) from None
    f.parafusar(f"PF{s}", lugares, lugar.E @ parafusos[0].eixo, {**v, "diametro": f.auto["diametro"]})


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


def _vista(f: Feito, g: mef.Ligacao, parafusos: list, vistas: dict) -> None:
    """A chapa de ligação de frente; sem ela, a alma da viga e o que se solda nela."""
    nome = next((n for n in vistas if n.startswith(("Chapa de topo", "Chapa do canto"))), None)
    if nome is None:
        return
    origem, u, v, contorno = vistas[nome]
    no_plano = lambda q: (1000 * float((q - origem) @ u), 1000 * float((q - origem) @ v))  # noqa: E731
    furos = [(*no_plano(x.centro), x.d + x.folga) for x in parafusos]
    _conferir_furos(f, contorno, furos, parafusos[0].d) if furos else None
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
