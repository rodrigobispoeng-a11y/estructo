"""O recorte do perfil no encontro com outro (MET.34, pedido do Eng. Rodrigo de 25/12/2026: «recortar no encontro com outro perfil», como no
Advance Steel). Sem Qt.

É uma macro de ligação que só corta: reto na face da outra peça, com as mesas recortadas onde elas se cruzam, ou em meia esquadria nas duas. O
perfil que acaba antes da outra peça cresce até ela. O tubo que chega em tubo redondo sai com a boca de lobo (MET.34b). O perfil curvo entra pela
tangente do arco no lugar do encontro, cortado ou recebendo a outra peça (MET.34d). A linha lançada não muda, e o pórtico continua o mesmo.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.geometria import boca_de_lobo as bl
from estructo.geometria import canto_do_recorte as cr
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.ligacoes_modelo import LigacaoInvalida

PARA_DENTRO = 1.0                # m: a peça que passa da outra se corta até aqui
ENTRE_EIXOS = 0.10               # m: até aqui os eixos das duas peças da meia esquadria se encontram
NO_MESMO_NO = 0.25               # m entre as pontas que chegam juntas a uma terceira peça
COSSENO = lm.COSSENO_DO_CORTE + 0.01
FLECHA_NA_FACE = 3.0             # mm: quanto o perfil curvo pode se afastar do pedaço reto na largura da peça que chega (D-3466), como na chapa simples
TORTA = "quase paralela"


def recortar(obra, v: dict, f) -> None:
    (_meia_esquadria if v["forma"] == lm.MEIA_ESQUADRIA else _reto)(obra, v, f)


def _cortavel(obra, ident: str) -> None:
    if obra.tipo(ident) == ps.PILAR:
        raise LigacaoInvalida(f"{obra.nome(ident)} é um pilar, e o recorte é da viga ou da barra que chega nele (D-3460)")


def _alcanca(obra, ident: str, ponto) -> None:
    """A viga do pavimento não cresce além da linha dela: quem a leva até o apoio é a linha."""
    if obra.tipo(ident) != ps.VIGA:
        return
    pontos = obra.todas[ident][1].pontos
    a, b, p = (np.array(x[:2], float) for x in (pontos[0], pontos[-1], ponto))
    L = float(np.linalg.norm(b - a))
    s = float((p - a) @ (b - a)) / L
    if not -0.005 <= s <= L + 0.005:
        raise LigacaoInvalida(f"a linha de {obra.nome(ident)} acaba antes da outra peça: leve a ponta até lá com «Ajustar ponta»")


def encontros(obra, peca: str, outra: str) -> list:
    """Cada ponta da peça que chega à face da outra, também fora do esquadro. Como `ligacoes_metalicas._encontros`, sem pedir que a face fique
    perpendicular à largura da peça."""
    saida, rasa = [], False
    for q, ponta, fora in obra.pontas(peca):
        if q.s1 - q.s0 < gl.TOCO:
            continue
        e = _na_face(obra, outra, q, ponta, fora)
        if isinstance(e, gl._Encontro) and peca in obra.arcos:  # noqa: SLF001
            e = _na_ponta_do_arco(obra, peca, outra, e, ponta + 0.005 * fora, 1.0 if fora @ q.R[:, 0] > 0 else -1.0)
        if isinstance(e, gl._Encontro):  # noqa: SLF001
            saida.append(e)
        rasa = rasa or e == TORTA
    if not saida:
        raise LigacaoInvalida(f"{obra.nome(peca)} chega quase paralela à face de {obra.nome(outra)}" if rasa else
                              f"nenhuma ponta de {obra.nome(peca)} chega a {obra.nome(outra)}")
    return saida


def _na_face(obra, outra: str, q, ponta, fora):
    """O encontro de uma ponta com a face da outra; `TORTA` se chega quase paralela, None se não chega."""
    dentro = min(PARA_DENTRO, (q.s1 - q.s0) / 2)
    p = ponta - dentro * fora

    def batida(ws):
        batidas = [(ts[0][0], w) for w in ws if (ts := [t for t in w.trechos(p, fora) if t[1] > 1e-6])]
        return min((b for b in batidas if -1e-6 <= b[0] <= dentro + gl.ALEM), key=lambda b: b[0], default=None)
    achada = batida(obra.trechos.get(outra) or obra.de[outra])
    if outra in obra.arcos:                                  # o pedaço reto que toca o arco onde a peça chega; a junta de dois trechos pode escapar da reta
        perto = ponta if achada is None else p + achada[0] * fora
        for _ in range(5):
            w = obra.ao_lado(outra, perto)
            nova = batida([w]) if w is not None else None
            if nova is None:
                break
            achada = nova
            perto = p + nova[0] * fora
    if achada is None:
        return None
    t, w = achada
    face = p + t * fora
    n = gl._normal(w, face, fora)  # noqa: SLF001
    cos = float(-n @ fora)
    if cos < COSSENO:
        return TORTA
    Z = np.cross(n, q.R[:, 1])
    Z = gl._uni(Z if Z @ q.R[:, 2] > 0 else -Z)  # noqa: SLF001
    Y = gl._uni(q.R[:, 1] - (q.R[:, 1] @ n) * n)  # noqa: SLF001
    em_pe = abs(float(w.R[:, 0] @ Z)) >= abs(float(w.R[:, 0] @ Y))
    e = gl._Encontro(q, w, face, n, Y, Z, float(-fora @ Z) / cos, cos, ponta + 0.005 * fora, em_pe)  # noqa: SLF001
    if q.secao1:
        gl._abrir(e)                                         # noqa: SLF001
    if w.secao1:
        p = pf.perfil(q.nome)
        e.apoio, e.w = w, gl._apoio_no_lugar(w, e.o, (p.h if em_pe else p.b) / cos / 2000)  # noqa: SLF001
    return e


def _na_ponta_do_arco(obra, peca: str, outra: str, e, fim, sentido: float):
    """MET.34d: o encontro do perfil curvo, pela tangente no lugar em que o arco chega à face."""
    from estructo.geometria.solidos_metalicos import no_plano
    for _ in range(4):                                       # a face pode ser curva, a do tubo redondo
        q = obra.na_tangente(peca, no_plano(obra.arcos[peca], e.o, e.X), sentido)
        e = _na_face(obra, outra, q, q.origem, sentido * q.R[:, 0])
        if not isinstance(e, gl._Encontro):  # noqa: SLF001
            return e
    e.fim = fim
    return e


def _da_curva(obra, outra: str, e, secao, fora) -> float:
    """mm a mais de recuo na peça que chega ao perfil curvo pelo lado de dentro do arco, para as beiradas dela não entrarem nele. Recusa a curva
    fechada demais para a largura da peça (D-3466)."""
    arco = obra.arcos.get(outra)
    if arco is None:
        return 0.0
    ao_longo, meia = e.w.R[:, 0], 0.0
    for u, b in secao:
        x = u * e.q.R[:, 1] + b * e.q.R[:, 2]
        meia = max(meia, abs(float((x - float(x @ e.X) / float(fora @ e.X) * fora) @ ao_longo)))
    raio = e.w.origem - np.array(arco.centro)
    flecha = 1000 * (arco.raio - math.sqrt(max(arco.raio ** 2 - meia ** 2, 0.0))) * float(e.X @ gl._uni(raio))  # noqa: SLF001
    if abs(flecha) > FLECHA_NA_FACE:
        chega = next(i for i in obra.x.pecas[:2] if i != outra)
        raise LigacaoInvalida(f"{obra.nome(outra)} se afasta {abs(flecha):.0f} mm da reta na largura de {obra.nome(chega)}: "
                              f"o recorte vale até {FLECHA_NA_FACE:.0f} mm (D-3466)")
    return max(0.0, -flecha)


def _reto(obra, v: dict, f) -> None:
    peca, outra = obra.x.pecas[:2][::-1] if v["trocar"] else obra.x.pecas[:2]
    _cortavel(obra, peca)
    for e in encontros(obra, peca, outra):
        p, w, fora = pf.perfil(e.q.nome), pf.perfil(e.w.nome), -_eixo(e)
        alta = p.h                                           # os níveis do recorte contam na maior altura do perfil; a mesa os leva à de cada seção
        if e.mesas:
            p = gl._com_altura(e.q.nome, 2000 * _meia(e, e.o))                    # noqa: SLF001
        folga = v["folga"] + _da_curva(obra, outra, e, _secao_em(e, e.o), fora)
        if v["boca"] and peca in obra.arcos and w.forma == "TC" and p.forma in ("TC", "TR"):
            f.avisar("A ponta do tubo curvo sai plana: a boca de lobo é só do tubo reto (D-3466).")
        elif v["boca"] and v["angulo"] != lm.NO_ESQUADRO and w.forma == "TC" and p.forma in ("TC", "TR"):
            _boca(obra, peca, outra, e, p, w, folga, f)
            continue
        aba = gl._extensao(e.w, e, e.X)[1]  # noqa: SLF001
        aba = aba if aba > 1.0 else 0.0
        cima = baixo = 0.0
        onde = v["onde"]
        if aba and onde != lm.ANTES_DAS_MESAS:
            cima, baixo, passa = _mesas(e, p, w)
            passa = passa and not (peca in obra.arcos and (cima or baixo))
            if onde == lm.AUTOMATICO:
                onde = lm.NA_FACE if passa else lm.ANTES_DAS_MESAS
        if onde == lm.ANTES_DAS_MESAS:
            cima = baixo = 0.0
        f.auto.update(recorte_cima=cima, recorte_baixo=baixo)
        cima = cima if v["recorte_cima"] is None else v["recorte_cima"]
        baixo = baixo if v["recorte_baixo"] is None else v["recorte_baixo"]
        if peca in obra.arcos and (cima or baixo):
            raise LigacaoInvalida(f"{obra.nome(peca)} é um perfil curvo e não recebe recorte nas mesas: pare o perfil antes das mesas (D-3466)")
        if cima + baixo > p.h - 20.0:
            raise LigacaoInvalida("os recortes tiram quase toda a alma: pare o perfil antes das mesas")
        x = folga + (aba if onde == lm.ANTES_DAS_MESAS else 0.0)
        if v["angulo"] == lm.NO_ESQUADRO:
            x += _corre(e, x)
        ponto = _no_eixo(e, x)
        _alcanca(obra, peca, ponto)
        f.cortar(peca, ponto, _ate_onde(obra, peca, e, ponto, fora), fora if v["angulo"] == lm.NO_ESQUADRO else -e.X)
        # o recorte acaba depois da mesa da outra também na quina mais avançada da largura
        de_lado = 1000 * max(float(-(u * (e.q.R[:, 1] @ e.X))) for u, _b in e.q.secao)
        f.auto["recorte_comprimento"] = gl._acima(aba + de_lado + gl.FOLGA_DO_RECORTE) if cima or baixo else 0.0  # noqa: SLF001
        ate = f.auto["recorte_comprimento"] if v["recorte_comprimento"] is None else v["recorte_comprimento"]
        for tira, para in ((cima, 1.0), (baixo, -1.0)):
            if tira and ate > x + 0.5:
                sen = -float(e.q.R[:, 2] @ e.X)              # a seção pende para o apoio: a quina de cima chega antes do eixo (D-4371)
                fim = _no_eixo(e, _fim(e, ate, sen / math.sqrt(1.0 - sen * sen), tira, para))
                v0, v1 = sorted((para * (alta / 2 - tira), para * alta / 2))
                f.recortes.append((peca, gl._t(ponto), gl._t(fim), v0 / 1000, v1 / 1000, 0.0))  # noqa: SLF001
                fundo = [q + para * (_meia(e, q) - tira / 1000) * e.q.R[:, 2] for q in (ponto, fim)]      # na prévia, o canto do recorte na alma e a borda dele
                f.linhas += [(gl._t(fundo[0]), gl._t(fundo[1])), (gl._t(fundo[1]), gl._t(fim + para * _meia(e, fim) * e.q.R[:, 2]))]  # noqa: SLF001
        f.linhas += _contorno(e.q, ponto, fora if v["angulo"] == lm.NO_ESQUADRO else -e.X)


def _ate_onde(obra, peca: str, e, ponto, fora) -> np.ndarray:
    """Onde acaba o corte que começa em `ponto`. A viga que segue do outro lado do apoio perde deste lado só até o meio dele: o que há além é do corte
    de lá. A sobra curta que passa do apoio não é ponta de viga e sai junto."""
    if (e.fim - ponto) @ fora > 0.005:
        return e.fim
    alem, meia = [], pf.perfil(e.q.nome).h / 2000            # a sobra curta pode ter só um pedaço da altura
    for q in obra.de[peca]:
        a, b = sorted(float((p - ponto) @ fora) for p, _n in gl._pontas(q))  # noqa: SLF001
        if (a + b) / 2 > 0.0 and abs(float(q.R[:, 0] @ fora)) > 0.999 and float(np.linalg.norm(q.origem - ponto - float((q.origem - ponto) @ fora) * fora)) < meia:
            alem.append((a, b))
    if not alem:
        return ponto + 0.01 * fora
    a, b = min(alem)
    if b - max(a, 0.0) < gl.TOCO:
        return ponto + (b + 0.005) * fora
    meio = next(((t0 + t1) / 2 for t0, t1 in e.w.trechos(ponto, fora) if t1 > 1e-6), 0.01)
    return ponto + min(0.01, meio) * fora


def _no_eixo(e, x: float) -> np.ndarray:
    """O ponto da linha do meio da peça a `x` mm da face. A da altura variável não é a linha lançada (D-4372)."""
    if not e.mesas:
        return e.o + _eixo(e) * (x / e.cos / 1000.0)
    a, b = (gl._meio_em(e.q, s) for s in (e.q.s0, e.q.s1))   # noqa: SLF001
    return a + float((e.o + x / 1000 * e.X - a) @ e.X) / float((b - a) @ e.X) * (b - a)


def _meia(e, ponto) -> float:
    """m: a meia altura da peça na seção que passa em `ponto`."""
    baixo, cima = gl._faces_em(e.q, float(e.q.local(ponto)[0]))  # noqa: SLF001
    return (cima - baixo) / 2


def _secao_em(e, ponto):
    """m: o contorno da seção que passa em `ponto`, com o meio da altura na origem."""
    return pf.contorno(gl._com_altura(e.q.nome, 2000 * _meia(e, ponto))) if e.mesas else e.q.secao  # noqa: SLF001


def _corre(e, x: float) -> float:
    """mm que a quina mais avançada da ponta no esquadro passa da linha do meio, com o corte a `x` mm dela."""
    corre = 0.0
    for _ in range(4 if e.mesas else 1):                     # na altura variável, a seção muda com o lugar do corte
        corre = 1000 * max(float(-((u * e.q.R[:, 1] + b * e.q.R[:, 2]) @ e.X)) for u, b in _secao_em(e, _no_eixo(e, x + corre)))
    return corre


def _fim(e, ate: float, tan: float, tira: float, para: float) -> float:
    """`cr.fim_do_recorte` com a altura que a peça tem onde o recorte acaba; `para`: ±1, a mesa de cima ou a de baixo."""
    fim = ate
    for _ in range(4 if e.mesas else 1):
        meia = 1000 * _meia(e, _no_eixo(e, fim))
        fim = cr.fim_do_recorte(ate, tan, para * (meia - tira), para * meia)
    return fim


def _boca(obra, peca: str, outra: str, e, p, w, folga: float, f) -> None:
    """MET.34b: o tubo até o tubo redondo, com a ponta na curva dele. O corte reto da ligação fica na geratriz mais comprida."""
    fora, Y, Z = -_eixo(e), e.q.R[:, 1], e.q.R[:, 2]
    secao = bl.adensada(pf.contorno(p))
    boca = (e.w.origem, e.w.R[:, 0], (w.b / 2 + folga) / 1000)
    try:
        andam = bl.recuos(p, secao, e.o, Y, Z, fora, boca)
    except bl.ForaDoTubo as erro:
        raise LigacaoInvalida(f"{obra.nome(peca)} não cabe inteiro em {obra.nome(outra)}: {erro}. Desligue «Boca de lobo no tubo» para a ponta plana") from None
    ponto = e.o + float(andam.max()) * fora
    _alcanca(obra, peca, e.o)                                # daí à curva, a viga cresce com a ligação
    f.auto.update(recorte_cima=0.0, recorte_baixo=0.0, recorte_comprimento=0.0)
    f.cortar(peca, ponto, e.fim if (e.fim - ponto) @ fora > 0.005 else ponto + 0.01 * fora, fora)
    eixo = boca[1]
    f.bocas.append((peca, gl._t(ponto), gl._t(boca[0] + float((ponto - boca[0]) @ eixo) * eixo), gl._t(eixo), round(boca[2], 9)))  # noqa: SLF001
    curva = [gl._t(e.o + a * Y + b * Z + s * fora) for (a, b), s in zip(secao, andam)]  # noqa: SLF001
    f.linhas += list(zip(curva, [*curva[1:], curva[0]]))


def _eixo(e) -> np.ndarray:
    """Do apoio para dentro da peça."""
    x = e.q.R[:, 0]
    return x if x @ e.X > 0 else -x


def _mesas(e, p, w) -> tuple[float, float, bool]:
    """(recorte em cima, embaixo, a peça passa entre as mesas da outra?), em mm."""
    if w.forma in ("TR", "TC"):
        return 0.0, 0.0, True
    fora = -_eixo(e)
    if e.em_pe:                                              # a outra corre na altura da peça: as mesas dela ficam dos lados
        y0, y1 = gl._extensao(e.w, e, e.Y)  # noqa: SLF001
        meia = p.b / 2 * e.cos / math.hypot(e.cos, float(fora @ e.Z))
        return 0.0, 0.0, -meia >= y0 + w.tf - 0.5 and meia <= y1 - w.tf + 0.5
    # só a inclinação em elevação estica a altura da seção na face
    alto = replace(e, cos=e.cos / math.hypot(e.cos, float(fora @ e.Z)))
    cima, baixo = gl._recortes_na_viga(alto, p, w)  # noqa: SLF001
    return cima, baixo, not (cima or baixo) or p.forma in ("I", "U", "Ue") and cima + baixo <= p.h - 60.0


def _meia_esquadria(obra, v: dict, f) -> None:
    """As duas peças no plano que passa pelos dois cantos em que as faces delas se encontram; nas de mesma altura é a bissetriz."""
    a, b = obra.x.pecas[:2]
    _cortavel(obra, a)
    _cortavel(obra, b)
    achadas = []
    for q in obra.de[a]:
        for r in obra.de[b]:
            for p, fp in gl._pontas(q):  # noqa: SLF001
                for s, fs in gl._pontas(r):  # noqa: SLF001
                    if (x := _cruzamento(p, fp, s, fs)) is not None:
                        achadas.append((*x, q, fp, r, fs))
    if not achadas:
        raise LigacaoInvalida(f"as pontas de {obra.nome(a)} e {obra.nome(b)} não se encontram")
    perto = min(x[0] for x in achadas)
    for longe, o, q, fp, r, fs in achadas:
        if longe > perto + 0.05:
            continue
        Z = np.cross(fp, fs)
        if float(np.linalg.norm(Z)) < 0.10:
            raise LigacaoInvalida("as duas peças estão alinhadas: use uma emenda")
        Z = gl._uni(Z)  # noqa: SLF001
        # em cada peça, a direção do plano que olha para o lado de fora do canto
        lados = []
        for x, d, outra in ((q, fp, fs), (r, fs, fp)):
            u = gl._uni(np.cross(Z, d))  # noqa: SLF001
            u = u if u @ outra > 0 else -u
            c = [float((s * x.R[:, 1] + t * x.R[:, 2]) @ u) for s, t in x.secao]
            lados.append((d, u, min(c), max(c)))
        (d1, u1, i1, j1), (d2, u2, i2, j2) = lados
        cantos = [_encontro_de_retas(m1 * u1, d1, m2 * u2, d2) for m1, m2 in ((i1, i2), (j1, j2))]
        no_plano = cantos[1] - cantos[0]
        n = gl._uni(np.cross(Z, no_plano))  # noqa: SLF001
        for ident, x, d in ((a, q, fp), (b, r, fs)):
            m = n if n @ d > 0 else -n
            cos = float(m @ d)
            if cos < COSSENO:
                raise LigacaoInvalida("o ângulo entre as peças é fechado demais para a meia esquadria")
            ponto = o + (float((cantos[0] @ m)) - v["folga"] / 2000.0) / cos * d
            eixo = x.origem + ((ponto - x.origem) @ x.R[:, 0]) * x.R[:, 0]
            _alcanca(obra, ident, eixo)
            fim = max(float((p - eixo) @ d) for p, _f in gl._pontas(x))  # noqa: SLF001
            f.cortar(ident, eixo, eixo + max(fim + 0.005, 0.01) * d, m)
            f.linhas += _contorno(x, eixo, m)


def _cruzamento(p, fp, s, fs):
    """(o que falta ou sobra até o cruzamento, ele) dos dois eixos; None quando passam longe um do outro ou das pontas."""
    c, w = float(fp @ fs), p - s
    if abs(c) > 0.995:
        return (float(np.linalg.norm(w)), (p + s) / 2) if float(np.linalg.norm(w)) < gl.ALEM else None
    d, e = float(fp @ w), float(fs @ w)
    t, u = (c * e - d) / (1 - c * c), (e - c * d) / (1 - c * c)
    a, b = p + t * fp, s + u * fs
    if max(abs(t), abs(u)) > gl.ALEM + 0.25 or float(np.linalg.norm(a - b)) > ENTRE_EIXOS:
        return None
    return max(abs(t), abs(u)), (a + b) / 2


def _encontro_de_retas(p, d, q, e) -> np.ndarray:
    """O cruzamento de duas retas do mesmo plano."""
    t, _r, _p, _s = np.linalg.lstsq(np.column_stack([d, -e]), q - p, rcond=None)
    return p + t[0] * d


def _contorno(q, ponto, n) -> list:
    """O contorno da seção no plano do corte, para a prévia: [(ponto, ponto)]."""
    pts = []
    for (u0, b0), (u1, b1) in zip(q.secao, q.secao1 or q.secao):             # cada aresta da peça, da seção de uma ponta à da outra
        a, b = (q.origem + s * q.R[:, 0] + u * q.R[:, 1] + v * q.R[:, 2] for s, u, v in ((q.s0, u0, b0), (q.s1, u1, b1)))
        pts.append(gl._t(a + float((ponto - a) @ n) / float((b - a) @ n) * (b - a)))  # noqa: SLF001
    return list(zip(pts, [*pts[1:], pts[0]]))


def candidatas(edificio, ids, todas, nova, v: dict) -> list:
    """Uma ligação por par que se encontra. Quando qualquer das duas podia ser cortada, corta-se a mais leve."""
    ja = {frozenset(x.pecas[:2]) for x in edificio.ligacoes_metalicas if x.tipo == lm.ENCONTRO}
    if v["forma"] == lm.MEIA_ESQUADRIA:
        return [nova(ids)] if len(ids) == 2 and frozenset(ids) not in ja else []

    def massa(i) -> float:
        return pf.perfil(ps.perfis_da_peca(*todas[i])[0]).massa
    pares, feitos = [], set(ja)
    with gl.muitas(edificio, len(ids)):
        for i in sorted((i for i in ids if todas[i][0] != ps.PILAR), key=massa):
            for j in ids:
                if i == j or frozenset((i, j)) in feitos or not gl._perto(todas[i], todas[j]):  # noqa: SLF001
                    continue
                try:
                    achados = encontros(gl._Obra(edificio, lm.LigacaoMetalica(tipo=lm.ENCONTRO, pecas=[i, j])), i, j)  # noqa: SLF001
                except LigacaoInvalida:
                    continue
                feitos.add(frozenset((i, j)))
                pares.append((i, j, [e.fim for e in achados]))
    return [nova([i, j]) for i, j, fins in pares if not _no_mesmo_no(i, j, fins, pares)]


def _no_mesmo_no(i: str, j: str, fins, pares) -> bool:
    """MET.34b: as duas chegam juntas a uma terceira, como as diagonais no banzo. Cada uma se corta nela, e não uma na outra; para a sobreposta,
    escolhem-se só as duas."""
    chegam = {k: f for a, k, f in pares if a == i and k != j}
    return any(a == j and k in chegam and any(np.linalg.norm(p - q) < NO_MESMO_NO for p in f for q in chegam[k] for r in fins if np.linalg.norm(p - r) < NO_MESMO_NO)
               for a, k, f in pares)
