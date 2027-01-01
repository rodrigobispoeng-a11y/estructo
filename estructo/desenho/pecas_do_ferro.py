"""Peças do desenho que pertencem a um ferro e o acompanham nas edições (pedidos do Eng. Rodrigo, 24/11/2026). Sem Qt.

1. «A cota deve acompanhar ao mover uma ponta de ferro no editor»: a cota da ponta solta do detalhe de viga (modelo
   V256 do escritório, `viga_desenho._cota`) é desenhada em peças soltas do conjunto do ferro:
   - a linha de cota, paralela à barra;
   - uma chamada perpendicular na ponta da barra e outra na face do pilar;
   - os tiques a 45° nas duas chamadas;
   - o valor em cm.
   As peças são achadas pela geometria (a chamada encosta na ponta do trecho reto). Quando a ponta anda, as peças da
   ponta andam junto, a linha de cota acompanha e o valor é refeito. Se a ponta chega à face, a cota sai.
2. «Espaçamento e quantidade de estribos acompanham o comprimento da faixa»: os textos da faixa de estribos da viga
   («N8 C/16» em cima, «26 ø 5 (410)» embaixo, `viga_desenho._faixa_estribo`) são refeitos pelo ferro. A quantidade
   segue a regra da armação, teto(L/s) posições (`vigas.armacao`, trecho / s), e o comprimento é o da faixa.

O documento está em m; as tolerâncias são em mm de papel (× escala / 1000).
"""
from __future__ import annotations

import copy
import math
import re
from dataclasses import dataclass, field

from estructo.desenho import estilos_cota as _ec

TOL_MM = 0.5                   # a chamada passa pela ponta
CHAMADA_PERTO_MM = 3.0         # a chamada começa até aqui da barra (no modelo, 1 mm)
TIQUE_MAX_MM = 4.0             # o tique tem 1,5 mm
TEXTO_PERTO_MM = 6.0           # o valor fica a até 6 mm da linha de cota
TEXTO_FORA_MM = 15.0           # o valor fora das chamadas (cota curta) fica até aqui além delas
# o valor centrado precisa disto de folga entre as chamadas e, fora, fica isto além da linha de cota: o estilo de cota
# dos detalhes (`estilos_cota.em_tracos`, 06/12/2026; antes 1,2 e 0,6 mm)
FOLGA_TEXTO_MM = _ec.FOLGA_CABER_MM
AFASTA_TEXTO_FORA_MM = _ec.DETALHE.afastamento_texto_mm
_NUMERO = re.compile(r"^\d+$")


def chaves(o) -> frozenset:
    return frozenset(k for k in (getattr(o, "conjunto", "") or "").split("|") if k)


def trecho_do_corpo(f) -> int | None:
    """O índice do trecho reto mais longo do ferro; None sem trecho."""
    pts = [tuple(map(float, q)) for q in f.pontos]
    if len(pts) < 2:
        return None
    comp = [math.dist(p, q) for p, q in zip(pts, pts[1:])]
    return max(range(len(comp)), key=lambda i: (comp[i], -abs(i - (len(comp) - 1) / 2)))


def corpo(f, k: int | None = None):
    """(a, b, u) do trecho reto mais longo do ferro (ou do trecho `k`); None sem trecho."""
    pts = [tuple(map(float, q)) for q in f.pontos]
    if k is None:
        k = trecho_do_corpo(f)
    if k is None or not 0 <= k < len(pts) - 1:
        return None
    a, b = pts[k], pts[k + 1]
    lc = math.dist(a, b)
    if lc < 1e-12:
        return None
    return a, b, ((b[0] - a[0]) / lc, (b[1] - a[1]) / lc)


def _mesmo_conjunto(doc, obj):
    """As peças soltas que podem ser do ferro: as do conjunto dele; sem conjunto, as soltas."""
    ch = chaves(obj)
    for o in doc.objetos:
        if o.id == obj.id or o.ferro is not None or o.tabela is not None:
            continue
        co = chaves(o)
        if (ch and co and co <= ch) or (not ch and not co):
            yield o


def _da_chamada(doc, obj):
    """As peças soltas da chamada do ferro: as do conjunto dele e as da chamada comum com outra posição («N2|N3», o
    estribo e o grampo do pilar numa chamada só); sem conjunto, as soltas."""
    ch = chaves(obj)
    for o in doc.objetos:
        if o.id == obj.id or o.ferro is not None or o.tabela is not None:
            continue
        co = chaves(o)
        if (ch and co and co & ch) or (not ch and not co):
            yield o


@dataclass
class CotaDaPonta:
    """As peças da cota da ponta solta, em coordenadas da barra (t ao longo de u a partir da ponta, n na normal)."""
    ponta: tuple
    u: tuple
    linha: object                       # ObjetoDesenho
    chamada: object
    face: object
    tiques: list = field(default_factory=list)       # os da ponta
    texto: object = None
    t_face: float = 0.0
    alem: float = 0.0                   # quanto a linha de cota passa das chamadas

    @property
    def ids(self) -> list[str]:
        saida = [self.linha.id, self.chamada.id, self.face.id, *(o.id for o in self.tiques)]
        return saida + ([self.texto.id] if self.texto is not None else [])

    def todas(self, doc) -> list[str]:
        """Os ids de todas as peças, com os tiques da face (para apagar a cota inteira)."""
        tn = _tn(self.ponta, self.u)
        mm = float(doc.escala) / 1000.0
        n_l = tn(self.linha.primitiva.pontos[0])[1]
        extra = [o.id for o in _linhas(doc.objetos) if o.id not in self.ids and _e_tique(o, tn, self.t_face, n_l, mm)]
        return self.ids + extra


def _tn(p0, u):
    def f(q):
        dx, dy = float(q[0]) - p0[0], float(q[1]) - p0[1]
        return dx * u[0] + dy * u[1], -dx * u[1] + dy * u[0]
    return f


def _linhas(objetos):
    return [o for o in objetos if o.primitiva is not None and o.primitiva.tipo == "Linha"
            and len(o.primitiva.pontos) == 2]


def _e_tique(o, tn, t, n, mm) -> bool:
    (t0, n0), (t1, n1) = (tn(q) for q in o.primitiva.pontos)
    return (math.hypot(t1 - t0, n1 - n0) <= TIQUE_MAX_MM * mm and abs((t0 + t1) / 2 - t) <= TOL_MM * mm
            and abs((n0 + n1) / 2 - n) <= TOL_MM * mm and abs(t1 - t0) > 1e-9 and abs(n1 - n0) > 1e-9)


def cota_da_ponta(doc, obj, ponta, u) -> CotaDaPonta | None:
    """A cota da ponta solta do ferro `obj` na `ponta` (do trecho reto, direção `u` da barra), ou None."""
    mm = float(doc.escala) / 1000.0
    tol = TOL_MM * mm
    ponta = (float(ponta[0]), float(ponta[1]))
    tn = _tn(ponta, u)
    pecas = list(_mesmo_conjunto(doc, obj))
    linhas = _linhas(pecas)
    perp, para = [], []
    for o in linhas:
        (t0, n0), (t1, n1) = (tn(q) for q in o.primitiva.pontos)
        if abs(t1 - t0) < tol and abs(n1 - n0) > tol:
            perp.append((o, (t0 + t1) / 2, *sorted((n0, n1), key=abs)))
        elif abs(n1 - n0) < tol and abs(t1 - t0) > tol:
            para.append((o, (n0 + n1) / 2, min(t0, t1), max(t0, t1)))
    for c, tc, perto, longe in perp:
        if abs(tc) > tol or abs(perto) > CHAMADA_PERTO_MM * mm or perto * longe < 0:
            continue
        lado = 1.0 if longe > 0 else -1.0
        # a linha de cota corta a chamada entre a barra e a ponta de longe, do mesmo lado
        linhas_c = [(lo, nl, ta, tb) for lo, nl, ta, tb in para
                    if nl * lado > abs(perto) and abs(nl) < abs(longe) + tol and ta < -tol and tb > tol]
        for lo, nl, ta, tb in sorted(linhas_c, key=lambda x: abs(abs(longe) - abs(x[1]))):
            faces = [(fo, tf) for fo, tf, fp, fl in perp if fo is not c and abs(tf) > tol and ta - tol <= tf <= tb + tol
                     and abs(fl - longe) < tol and fp * lado >= 0 and abs(fp) <= abs(nl)]
            if not faces:
                continue
            face, t_face = min(faces, key=lambda x: abs(x[1]))
            alem = max(tb - max(0.0, t_face), min(0.0, t_face) - ta)
            tiques = [o for o in linhas if o is not lo and o is not c and o is not face and _e_tique(o, tn, 0.0, nl, mm)]
            # o valor: o número perto da linha de cota; entre vários (a quantidade da chamada «2 N2» fica perto), o
            # que vale a distância medida e, empatando, o mais perto do meio da cota
            lo_t, hi_t = min(0.0, t_face), max(0.0, t_face)
            valor = round(abs(t_face) * 100.0)
            cands = []
            for o in pecas:
                an = o.anotacao
                if an is None or an.tipo != "Texto" or not an.pontos or not _NUMERO.match((an.texto or "").strip()):
                    continue
                tt, nt = tn(an.pontos[0])
                if abs(nt - nl) <= TEXTO_PERTO_MM * mm and lo_t - TEXTO_FORA_MM * mm <= tt <= hi_t + TEXTO_FORA_MM * mm:
                    cands.append((int(an.texto.strip()) != valor, abs(nt - nl), abs(tt - (lo_t + hi_t) / 2), o))
            texto = min(cands, key=lambda x: x[:3])[3] if cands else None
            return CotaDaPonta(ponta, u, lo, c, face, tiques, texto, t_face, alem)
    return None


def _mover(o, dx, dy):
    d = copy.deepcopy(o)
    alvo = d.primitiva if d.primitiva is not None else d.anotacao
    alvo.pontos = [(float(x) + dx, float(y) + dy) for x, y in alvo.pontos]
    return d


def acompanhar_cota(doc, cota: CotaDaPonta, nova_ponta) -> tuple[dict, list]:
    """As peças da cota com a ponta em `nova_ponta`: ({id: objeto depois}, [ids que saem]). A ponta que chega à face
    (menos de 1 cm) leva a cota embora."""
    from estructo.desenho.fonte_romans import largura_do_texto
    mm = float(doc.escala) / 1000.0
    u = cota.u
    nrm = (-u[1], u[0])
    d = (float(nova_ponta[0]) - cota.ponta[0], float(nova_ponta[1]) - cota.ponta[1])
    du = d[0] * u[0] + d[1] * u[1]
    dn = d[0] * nrm[0] + d[1] * nrm[1]
    dist = abs(cota.t_face - du)
    valor = round(dist * 100.0)               # o documento está em m; a cota em cm (`viga_desenho`)
    if valor < 1:
        return {}, cota.todas(doc)
    sx, sy = nrm[0] * dn, nrm[1] * dn         # a fila da barra mudou: a cota inteira vai junto
    saida = {}
    # os tiques da face: o conjunto calculado uma vez (dentro da compreensão era refeito a cada objeto do documento, e a
    # prévia do grip travava a janela nas vigas grandes; pedido do Eng. Rodrigo, 26/11/2026)
    da_face = set(cota.todas(doc)) - set(cota.ids)
    for o in [cota.face] + [doc_o for doc_o in doc.objetos if doc_o.id in da_face]:
        saida[o.id] = _mover(o, sx, sy)
    for o in [cota.chamada, *cota.tiques]:
        saida[o.id] = _mover(o, sx + u[0] * du, sy + u[1] * du)
    tn = _tn(cota.ponta, u)
    linha = copy.deepcopy(cota.linha)
    n_l = tn(cota.linha.primitiva.pontos[0])[1] + dn
    lo, hi = min(du, cota.t_face) - cota.alem, max(du, cota.t_face) + cota.alem

    def ponto(t, n):
        return (cota.ponta[0] + u[0] * t + nrm[0] * n, cota.ponta[1] + u[1] * t + nrm[1] * n)
    linha.primitiva.pontos = [ponto(lo, n_l), ponto(hi, n_l)]
    saida[linha.id] = linha
    if cota.texto is not None:
        t = copy.deepcopy(cota.texto)
        an = t.anotacao
        an.texto = str(valor)
        _tt, nt = tn(an.pontos[0])
        lt = largura_do_texto(an.texto, float(an.altura_texto)) * mm
        a, b = min(du, cota.t_face), max(du, cota.t_face)
        if b - a >= lt + FOLGA_TEXTO_MM * mm:
            tt = (a + b) / 2 - lt / 2
        else:
            tt = b + cota.alem + AFASTA_TEXTO_FORA_MM * mm
        an.pontos = [ponto(tt, nt + dn)] + list(an.pontos[1:])
        saida[t.id] = t
    return saida, []


def cotas_das_pontas(doc, obj) -> list[CotaDaPonta]:
    """As cotas das duas pontas do trecho reto do ferro (as que existem)."""
    c = corpo(obj.ferro) if obj.ferro is not None else None
    if c is None:
        return []
    a, b, u = c
    return [k for k in (cota_da_ponta(doc, obj, a, u), cota_da_ponta(doc, obj, b, u)) if k is not None]


# --- textos da faixa de estribos ---------------------------------------------------------------------------------------
_MARCA = re.compile(r"^N\d+(/N\d+)?$")
_ESPACAMENTO = re.compile(r"^C/[\d.,]+$")
_BITOLA = re.compile(r"^ø\s*[\d.,]+$")
_COMPRIMENTO = re.compile(r"^\(\d+\)$")
FAIXA_TEXTO_PERTO_MM = 6.0     # os textos da faixa ficam a até 6 mm da linha dela (`viga_desenho._faixa_estribo`)


def _texto_bitola(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".")


def _cm(v: float) -> str:
    """Como `viga_desenho._cm`: inteiro, para cima se tem fração."""
    return f"{math.ceil(v - 1e-6):d}" if abs(v - round(v)) > 1e-6 else f"{round(v):d}"


def e_faixa_de_estribos(f) -> bool:
    return f is not None and f.faixa is not None and (f.uso == "estribo" or f.tipo == "estribo")


def _regra(faixa) -> tuple[int, int]:
    """(estribos por posição, posições além de teto(L/s)) com que a faixa foi contada: a viga conta teto(L/s) posições
    (`vigas.armacao`); outro detalhe pode somar uma. Sem quantidade gravada, (1, 0)."""
    if len(faixa) != 4:
        return 1, 0
    la = math.dist(tuple(map(float, faixa[0])), tuple(map(float, faixa[1])))
    s, n = float(faixa[2]), int(faixa[3])
    base = max(1, math.ceil(la / s - 1e-9)) if s > 0 else 1
    # estribos por posição só quando a quantidade é múltiplo exato das posições (viga: 2 estribos por posição); senão
    # um por posição e as que sobram são a mais (no pilar, 40 = 25 + 15 no traspasse: com «round» davam 2 por
    # posição e a faixa encurtada não mudava a quantidade, 24/11/2026)
    pp = n // base if n >= base and n % base == 0 else 1
    return pp, max(0, n // pp - base)


def quantidade_pela_faixa(antes, depois) -> list | None:
    """A faixa nova do estribo quando o comprimento ou o espaçamento mudou, contada pela mesma regra da faixa de antes
    (`_regra`: na viga, teto(L/s) posições vezes os estribos por posição). None se nada mudou."""
    fa, fb = antes.faixa, depois.faixa
    la = math.dist(tuple(map(float, fa[0])), tuple(map(float, fa[1])))
    lb = math.dist(tuple(map(float, fb[0])), tuple(map(float, fb[1])))
    sa, sb = float(fa[2]), float(fb[2])
    if len(fa) != 4:
        return None                    # sem quantidade gravada, a faixa conta pela regra dela (`ferro_desenho.faixa_de`)
    if abs(la - lb) < 1e-9 and abs(sa - sb) < 1e-12 and len(fb) == 4:
        return None
    pp, extra = _regra(fa)
    n = (max(1, math.ceil(lb / sb - 1e-9)) + extra) * pp
    return [fb[0], fb[1], sb, n]


_CHAMADA_INTEIRA = re.compile(r"^(\d+)\s*N(\d+)\b(.*)$")
_ESPACAMENTO_NO_MEIO = re.compile(r"C/\s*\d+(?:[.,]\d+)?")


def _reescrito(tx: str, novos: dict) -> str:
    if _MARCA.match(tx):
        if tx.split("/", 1)[0] != novos.get("marca_antiga", tx.split("/", 1)[0]):
            return tx                                   # a outra posição da chamada comum («N2 N3»): fica
        resto = tx.split("/", 1)[1] if "/" in tx else ""
        return novos["marca"] + (f"/{resto}" if resto else "")
    if _ESPACAMENTO.match(tx):
        return novos["espacamento"]
    if _NUMERO.match(tx):
        return novos["quantidade"]
    if _BITOLA.match(tx):
        return novos["bitola"]
    if _COMPRIMENTO.match(tx):
        return novos["comprimento"]
    return tx


FORA_DA_FAIXA_MM = 40.0        # o texto dos estribos da fundação começa até aqui abaixo da ponta da faixa
_GAP_BLOCOS_MM = 4.0           # entre palavras da chamada da faixa há ~1 altura de texto; mais que 4 mm: outro bloco


def _so_o_bloco_do_meio(linhas: dict, u, la: float, mm: float, largura) -> tuple:
    """(linhas só com o bloco de texto mais perto do meio da faixa, ids dos outros blocos, soma das quantidades dos
    outros blocos, distância do centro do bloco ao meio da faixa ao longo dela; 0 com um bloco só). Bloco: textos cujos trechos ao longo da faixa se tocam (a menos de `_GAP_BLOCOS_MM`)."""
    from estructo.desenho.comandos_documento import chaves_do_conjunto
    itens = []
    for n, pal in linhas.items():
        for t, o in pal:
            an = o.anotacao
            c = math.cos(float(an.angulo)) * u[0] + math.sin(float(an.angulo)) * u[1]
            w = largura(an.texto, float(an.altura_texto)) * mm * c
            itens.append((min(t, t + w), max(t, t + w), n, t, o))
    if not itens:
        return linhas, set(), 0, 0.0
    # a chamada «N2 N3» do lance e a «N2» do trecho na fundação são de conjuntos diferentes, mesmo encostadas (TK.4d)
    por_dono: dict = {}
    for it in sorted(itens, key=lambda x: x[0]):
        por_dono.setdefault(chaves_do_conjunto(it[4]), []).append(it)
    blocos = []
    for dele in por_dono.values():
        blocos.append([dele[0]])
        fim = dele[0][1]
        for it in dele[1:]:
            if it[0] - fim > _GAP_BLOCOS_MM * mm:
                blocos.append([it])
            else:
                blocos[-1].append(it)
            fim = max(fim, it[1])
    if len(blocos) == 1:
        return linhas, set(), 0, 0.0
    meio = max(blocos, key=lambda b: -abs((min(x[0] for x in b) + max(x[1] for x in b)) / 2 - la / 2))
    saida: dict = {}
    for _a, _b, n, t, o in meio:
        saida.setdefault(n, []).append((t, o))
    outros = {x[4].id for b in blocos if b is not meio for x in b}
    q = 0
    for b in blocos:
        if b is meio:
            continue
        nums = [int(x[4].anotacao.texto.strip()) for x in b if x[4].anotacao.texto.strip().isdigit()]
        q += nums[0] if nums else 0
    # o bloco do meio guarda a distância ao meio da faixa (no pilar, o texto do lance fica no meio do lance, não da
    # faixa inteira que desce na fundação)
    return saida, outros, q, (min(x[0] for x in meio) + max(x[1] for x in meio)) / 2 - la / 2


def textos_da_faixa(doc, antes_obj, depois_obj) -> dict:
    """Os textos da faixa de estribos refeitos pelo ferro `depois_obj` e centrados na faixa nova: {id: objeto depois}.
    Os textos são os do conjunto do ferro perto da linha da faixa (antes), uma linha por base."""
    from estructo.desenho.fonte_romans import largura_do_texto
    fa, f = antes_obj.ferro, depois_obj.ferro
    if not (e_faixa_de_estribos(fa) and e_faixa_de_estribos(f)):
        return {}
    mm = float(doc.escala) / 1000.0
    a0, a1 = tuple(map(float, fa.faixa[0])), tuple(map(float, fa.faixa[1]))
    la = math.dist(a0, a1)
    if la < 1e-12:
        return {}
    u = ((a1[0] - a0[0]) / la, (a1[1] - a0[1]) / la)
    tn = _tn(a0, u)
    vizinhas = [sorted((tn(o.ferro.faixa[0])[0], tn(o.ferro.faixa[1])[0])) for o in doc.objetos
                if o.id != antes_obj.id and e_faixa_de_estribos(o.ferro) and o.ferro.marca == fa.marca and _na_linha(o.ferro.faixa[0], a0, a1)
                and _na_linha(o.ferro.faixa[1], a0, a1)]
    linhas: dict = {}
    q_abaixo = 0
    lances = lances_das_pecas(doc)
    # os da fundação são da faixa que desce até eles: a do lance deles ou, sem o lance gravado, a mais baixa
    mais_baixa = not any(q1 <= 1e-6 for _q0, q1 in vizinhas)
    for o in _da_chamada(doc, antes_obj):
        an = o.anotacao
        if an is None or an.tipo != "Texto" or not an.pontos or not an.texto:
            continue
        t, n = tn(an.pontos[0])
        if abs(n) > FAIXA_TEXTO_PERTO_MM * mm:
            continue
        if not -5 * mm <= t <= la + 5 * mm:
            # os da fundação, com o texto inteiro abaixo da faixa (embutimento curto), também são barras dela: saem da
            # conta do texto do lance («28 ø 5 C/12» e «3 ø 5 C/12» de uma faixa de 31)
            if (lances[o.id] == lances.get(antes_obj.id) if o.id in lances else mais_baixa) \
                    and -FORA_DA_FAIXA_MM * mm <= t < 0.0 and _NUMERO.match(an.texto.strip()) \
                    and not any(q0 <= t <= q1 for q0, q1 in vizinhas):
                q_abaixo += int(an.texto.strip())
            continue
        if not 0.0 <= t <= la and any(q0 <= t <= q1 for q0, q1 in vizinhas):
            continue                                     # o texto da faixa ao lado, da mesma posição (TK.4d)
        linhas.setdefault(round(n, 6), []).append((t, o))
    # a faixa pode ter mais de um bloco de texto ao longo dela: no pilar, o «Nk / q ø φ C/s» dos estribos dentro da
    # fundação (D-420) fica no trecho abaixo do nível da base, separado do texto do lance. Só o bloco do meio da faixa
    # se refaz e se centra; os outros ficam onde estão, com a quantidade deles, que sai da conta do bloco do meio
    # (pedido do Eng. Rodrigo, 26/11/2026: «arrastar a faixa no editor de pilar desloca também a faixa de baixo»)
    linhas, outros_blocos, q_outros, desvio_meio = _so_o_bloco_do_meio(linhas, u, la, mm, largura_do_texto)
    b0, b1 = tuple(map(float, f.faixa[0])), tuple(map(float, f.faixa[1]))
    lb = math.dist(b0, b1)
    if lb < 1e-12:
        return {}
    v = ((b1[0] - b0[0]) / lb, (b1[1] - b0[1]) / lb)
    nv = (-v[1], v[0])
    s = float(f.faixa[2])
    q = int(f.faixa[3]) if len(f.faixa) == 4 else max(1, math.ceil(lb / s - 1e-9))
    por_posicao, _extra = _regra(fa.faixa)
    novos = {"marca": f"N{f.marca}", "marca_antiga": f"N{fa.marca}", "espacamento": f"C/{_texto_bitola(s * 100.0)}",
             "quantidade": str(max(1, q // por_posicao - q_outros - q_abaixo)), "bitola": f"ø {_texto_bitola(float(f.bitola))}",
             "comprimento": f"({_cm(lb * 100.0)})"}
    saida = {}
    for n, palavras in linhas.items():
        palavras.sort(key=lambda x: x[0])
        # a linha segue a direção do próprio texto (no pilar, o texto da faixa vertical lê de baixo para cima)
        ang = float(palavras[0][1].anotacao.angulo)
        dirt = (math.cos(ang), math.sin(ang))
        if abs(dirt[0] * v[1] - dirt[1] * v[0]) > 1e-6:
            continue                                     # texto atravessado na faixa: fica como está
        sentido = 1.0 if dirt[0] * u[0] + dirt[1] * u[1] >= 0 else -1.0
        palavras.sort(key=lambda x: sentido * x[0])
        textos = [_reescrito(o.anotacao.texto.strip(), novos) for _t, o in palavras]
        larg_a = [largura_do_texto(o.anotacao.texto, float(o.anotacao.altura_texto)) * mm for _t, o in palavras]
        larg_b = [largura_do_texto(tx, float(o.anotacao.altura_texto)) * mm for tx, (_t, o) in zip(textos, palavras)]
        vaos = [max(0.0, abs(palavras[i + 1][0] - palavras[i][0]) - larg_a[i]) for i in range(len(palavras) - 1)]
        total = sum(larg_b) + sum(vaos)
        meio = ((b0[0] + b1[0]) / 2 + nv[0] * n + v[0] * desvio_meio, (b0[1] + b1[1]) / 2 + nv[1] * n + v[1] * desvio_meio)
        x = -total / 2
        for i, ((_t0, o), tx) in enumerate(zip(palavras, textos)):
            d = copy.deepcopy(o)
            d.anotacao.texto = tx
            d.anotacao.pontos = [(meio[0] + dirt[0] * x, meio[1] + dirt[1] * x)]
            if d != o:
                saida[o.id] = d
            x += larg_b[i] + (vaos[i] if i < len(vaos) else 0.0)
    # a chamada inteira num texto só, longe da faixa («4 N1 C/15» no corte do bloco): quantidade e espaçamento novos
    feitos = {o.id for pal in linhas.values() for _t, o in pal} | outros_blocos
    for o in _da_chamada(doc, antes_obj):
        an = o.anotacao
        if o.id in feitos or an is None or an.tipo != "Texto" or not an.texto:
            continue
        m = _CHAMADA_INTEIRA.match(an.texto.strip())
        if not m or m.group(2) != str(int(fa.marca)):
            continue
        tx = f"{novos['quantidade']} N{int(f.marca)}{m.group(3)}"
        tx = _ESPACAMENTO_NO_MEIO.sub(novos["espacamento"], tx)
        if tx != an.texto:
            d = copy.deepcopy(o)
            d.anotacao.texto = tx
            saida[o.id] = d
        feitos.add(o.id)
    # a chamada do croqui em palavras soltas («36» «N2» «ø» «5» no pilar): a quantidade soma a diferença da faixa,
    # que é uma das faixas do croqui (pedido do Eng. Rodrigo, 24/11/2026: «a quantidade de estribos deve ser
    # atualizada de acordo com a alteração do comprimento da faixa»)
    qa = int(fa.faixa[3]) if len(fa.faixa) == 4 else max(1, math.ceil(la / float(fa.faixa[2]) - 1e-9))
    delta = max(1, q // por_posicao) - max(1, qa // por_posicao)
    if delta:
        saida.update(_quantidade_do_croqui(doc, antes_obj, feitos, int(fa.marca), delta, mm))
    return saida


_QUANTIDADE_DO_CROQUI = re.compile(r"^(\d+[xX])?(\d+)$")    # «36» ou «2x36» (grampos na seção × no lance)


def _quantidade_do_croqui(doc, antes_obj, feitos: set, marca: int, delta: int, mm: float) -> dict:
    from estructo.desenho.fonte_romans import largura_do_texto
    textos = [o for o in _da_chamada(doc, antes_obj) if o.id not in feitos and o.anotacao is not None
              and o.anotacao.tipo == "Texto" and o.anotacao.pontos and o.anotacao.texto]
    marcas = [o for o in textos if o.anotacao.texto.strip() == f"N{marca}"]
    # com a posição em vários lances (pilar), só o croqui do lance da faixa: o que fica na altura dela
    # as outras faixas da mesma posição (outros lances), pela marca: o conjunto gravado pode ser outro em cada lance
    irmas = [x.ferro for x in doc.objetos if x.id != antes_obj.id and x.ferro is not None
             and e_faixa_de_estribos(x.ferro) and int(x.ferro.marca or 0) == marca]

    lances = lances_das_pecas(doc)

    def na_altura(o, f) -> float:
        y = float(o.anotacao.pontos[0][1])
        ys = [float(f.faixa[0][1]), float(f.faixa[1][1])]
        return max(min(ys) - y, y - max(ys), 0.0)
    saida = {}
    for o in textos:
        an = o.anotacao
        m = _QUANTIDADE_DO_CROQUI.match(an.texto.strip())
        if not m:
            continue
        if o.id in lances and antes_obj.id in lances:                # o lance gravado vale sobre a altura (T.7b)
            if lances[o.id] != lances[antes_obj.id]:
                continue
        elif irmas and na_altura(o, antes_obj.ferro) >= min(na_altura(o, f) for f in irmas):
            continue
        elif not irmas and getattr(doc, "tipo", "") == "armadura_pilar" and na_altura(o, antes_obj.ferro) > 0.0:
            continue                         # pilar sem outra faixa: só o croqui na altura da faixa editada
        ang = float(an.angulo)
        u = (math.cos(ang), math.sin(ang))
        tn = _tn(tuple(map(float, an.pontos[0])), u)
        fim = largura_do_texto(an.texto, float(an.altura_texto)) * mm
        if not any(abs(math.sin(float(p.anotacao.angulo) - ang)) < 1e-6
                   and abs(tn(p.anotacao.pontos[0])[1]) < 1e-6
                   and 0.0 < tn(p.anotacao.pontos[0])[0] - fim <= 3.0 * float(an.altura_texto) * mm
                   for p in marcas):
            continue
        d = copy.deepcopy(o)
        d.anotacao.texto = (m.group(1) or "") + str(max(1, int(m.group(2)) + delta))
        saida[o.id] = d
    return saida


def _na_linha(p, a, b, tol: float = 1e-6) -> bool:
    """O ponto `p` sobre a reta de `a` a `b`."""
    lab = math.dist(a, b)
    if lab < 1e-12:
        return math.dist(p, a) <= tol
    return abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / lab <= tol


def _sobre(g0, g1, a0, a1) -> bool:
    """A faixa de `g0` a `g1` sobre a de `a0` a `a1`: na mesma reta e com um trecho comum (não só uma ponta)."""
    la = math.dist(a0, a1)
    if la < 1e-12 or not (_na_linha(g0, a0, a1) and _na_linha(g1, a0, a1)):
        return False
    u = ((a1[0] - a0[0]) / la, (a1[1] - a0[1]) / la)
    t0, t1 = sorted(((p[0] - a0[0]) * u[0] + (p[1] - a0[1]) * u[1]) for p in (g0, g1))
    return min(t1, la) - max(t0, 0.0) > 1e-6


def faixas_irmas(doc, antes_obj, depois_obj) -> dict:
    """Os ferros da mesma chamada comum com a faixa sobre a do ferro (no pilar, o grampo «N3» na faixa do estribo
    «N2», chamada «N2 N3 / 24 ø 5 C/12»): a faixa deles acompanha as pontas novas e a quantidade segue a regra
    (varredura de 24/11/2026). {id: objeto depois}."""
    fa, f = antes_obj.ferro, depois_obj.ferro
    if fa.faixa is None or f.faixa is None:
        return {}
    a0, a1 = tuple(map(float, fa.faixa[0])), tuple(map(float, fa.faixa[1]))
    b0, b1 = tuple(map(float, f.faixa[0])), tuple(map(float, f.faixa[1]))
    if math.dist(a0, b0) + math.dist(a1, b1) < 1e-12:
        return {}
    ch = chaves(antes_obj)
    if not ch:
        return {}
    comuns = set()
    for o in doc.objetos:
        co = chaves(o)
        if o.anotacao is not None and len(co) > 1 and co & ch:
            comuns |= co - ch
    saida = {}
    for o in doc.objetos:
        g = o.ferro
        if g is None or o.id == antes_obj.id or g.faixa is None or not chaves(o) & comuns:
            continue
        # cada ponta da faixa irmã que coincide com uma ponta da faixa editada vai com ela; no pilar com estribos na
        # fundação (D-420) o grampo começa no nível da base e só o topo é comum (pedido do Eng. Rodrigo, 26/11/2026)
        g0, g1 = tuple(map(float, g.faixa[0])), tuple(map(float, g.faixa[1]))
        if not _sobre(g0, g1, a0, a1):
            continue                    # a faixa do lance de cima só encosta na ponta: não é irmã
        da = (b0[0] - a0[0], b0[1] - a0[1])
        if math.dist(da, (b1[0] - a1[0], b1[1] - a1[1])) <= 1e-9:
            # a faixa inteira andou (sem mudar de tamanho): a irmã sobre a mesma linha anda junto, inteira
            if not (_na_linha(g0, a0, a1) and _na_linha(g1, a0, a1)):
                continue
            novas = [(g0[0] + da[0], g0[1] + da[1]), (g1[0] + da[0], g1[1] + da[1])]
        else:
            novas = [b0 if math.dist(gp, a0) <= 1e-6 else b1 if math.dist(gp, a1) <= 1e-6 else gp for gp in (g0, g1)]
        if (novas[0], novas[1]) == (g0, g1) or math.dist(novas[0], novas[1]) < 1e-9:
            continue
        d = copy.deepcopy(o)
        d.ferro.faixa = [novas[0], novas[1], *g.faixa[2:]]
        nova = quantidade_pela_faixa(g, d.ferro) if e_faixa_de_estribos(g) else None
        if nova is not None:
            d.ferro.faixa = nova
        saida[o.id] = d
        # o croqui do grampo («2x36 N3», «36 N3») acompanha a faixa como o do estribo (pedido do Eng. Rodrigo,
        # 24/11/2026: o «1x36» do grampo não seguia a faixa)
        if e_faixa_de_estribos(g) and e_faixa_de_estribos(d.ferro) and g.marca:
            pp, _x = _regra(g.faixa)
            qa, qb = (int(x.faixa[3]) if len(x.faixa) == 4 else None for x in (g, d.ferro))
            if qa is not None and qb is not None and max(1, qb // pp) != max(1, qa // pp):
                delta = max(1, qb // pp) - max(1, qa // pp)
                saida.update(_quantidade_do_croqui(doc, o, set(saida), int(g.marca), delta,
                                                   float(doc.escala) / 1000.0))
    return saida


def textos_do_comprimento(doc, antes_obj, depois_obj) -> dict:
    """O «C=» escrito à parte (viga e pilar no formato do TQS: «C=481» ou «6 N5 ø 10 C=328») com o comprimento novo
    do ferro esticado ou encurtado (pedido do Eng. Rodrigo, 24/11/2026). Só os textos do conjunto do ferro que são
    dele e não de outro ferro da mesma posição (`e_do_ferro`). {id: objeto depois}."""
    from estructo.desenho import ferro_desenho as fdz
    try:
        ca, cb = fdz.comprimento_cm(antes_obj.ferro), fdz.comprimento_cm(depois_obj.ferro)
    except (TypeError, ValueError, IndexError):
        return {}
    if ca == cb:
        return {}
    lances = lances_das_pecas(doc)
    padrao = re.compile(rf"C=\s*{ca}(?!\d)")
    ch = chaves(antes_obj)
    mesmos = [o for o in doc.objetos if o.ferro is not None and (chaves(o) == ch if ch else o.id == antes_obj.id)]
    saida = {}
    for o in _mesmo_conjunto(doc, antes_obj):
        an = o.anotacao
        if an is None or an.tipo != "Texto" or not an.texto or not an.pontos or not padrao.search(an.texto):
            continue
        if not e_do_ferro(doc, antes_obj, [o], mesmos, lances):
            continue
        n = copy.deepcopy(o)
        n.anotacao.texto = padrao.sub(f"C={cb}", an.texto)
        saida[o.id] = n
    return saida


# --- a chamada em palavras soltas («6» «N1» «ø 10» «C=195») segue o ferro (T.7b) --------------------------------------
_MARCAS_NO_TEXTO = re.compile(r"\bN\d+\b")


def lances_das_pecas(doc) -> dict[str, int]:
    """{id: lance} das peças do detalhe do pilar, gravado quando ele é desenhado (`pilar_detalhe`); {} nos outros."""
    ap = doc.aplicacao if isinstance(getattr(doc, "aplicacao", None), dict) else {}
    return {k: i for i, ids in enumerate(ap.get("pecas_dos_lances") or ()) for k in ids}


def lances_agrupados(doc) -> dict[int, int]:
    """{lance: o primeiro do grupo} dos lances do detalhe do pilar que têm uma seção só para vários (T.7l)."""
    ap = doc.aplicacao if isinstance(getattr(doc, "aplicacao", None), dict) else {}
    return {i: a for a, b in ap.get("secoes_agrupadas") or () for i in range(a, b + 1)}


def e_do_ferro(doc, obj, textos: list, mesmos: list, lances: dict, so_com_lance: bool = False) -> bool:
    """Os textos são deste ferro, entre os `mesmos` da mesma posição? No pilar vale o lance gravado: as barras alternam
    de lado, o traspasse da de baixo encosta na chamada da de cima e, na emenda alternada, o pé fica acima da chamada.
    Sem o lance (outros detalhes, desenho antigo), o ferro mais perto; `so_com_lance`: no pilar sem o lance, nenhum."""
    from estructo.desenho import comandos_documento as cd
    if len(mesmos) < 2:
        return True
    do_texto = {lances.get(o.id) for o in textos}
    no_lance = [f for f in mesmos if lances.get(f.id) in do_texto] if None not in do_texto else []
    if no_lance:
        mesmos = no_lance
    elif so_com_lance and getattr(doc, "tipo", "") == "armadura_pilar":
        return False
    d = {f.id: min(cd._dist_ao_ferro(o, f.ferro) for o in textos) for f in mesmos}
    return d.get(obj.id, math.inf) <= min(d.values()) + 1e-9


def linhas_da_chamada(doc, obj, atuais: dict | None = None) -> list[list]:
    """As linhas de texto do conjunto do ferro que dizem só a posição dele («6 N1 ø 10 C=195», na elevação e na seção),
    cada uma com as palavras na ordem de leitura. Com a posição em mais de um ferro (pilar com vários lances), só as
    linhas deste (`e_do_ferro`). `atuais` {id: objeto} vale no lugar do objeto do documento."""
    from estructo.desenho.fonte_romans import largura_do_texto
    atuais = atuais or {}
    marca, ch, mm = f"N{int(obj.ferro.marca or 0)}", chaves(obj), float(doc.escala) / 1000.0
    if not ch:
        return []
    mesmos = [o for o in doc.objetos if o.ferro is not None and chaves(o) & ch and o.ferro.marca == obj.ferro.marca]
    lances = lances_das_pecas(doc)
    grupos: dict = {}
    for o in doc.objetos:
        o = atuais.get(o.id, o)
        an = o.anotacao
        if an is None or an.tipo != "Texto" or not an.texto or not an.pontos or chaves(o) != ch:
            continue
        ang = float(an.angulo)
        t, n = _tn((0.0, 0.0), (math.cos(ang), math.sin(ang)))(an.pontos[0])
        grupos.setdefault((lances.get(o.id), round(ang, 6), round(n, 5)), []).append((t, o))
    saida = []
    for palavras in grupos.values():
        palavras.sort(key=lambda x: x[0])
        blocos, fim = [], None
        for t, o in palavras:
            if fim is None or t - fim > _GAP_BLOCOS_MM * mm:
                blocos.append([])
            blocos[-1].append(o)
            fim = t + largura_do_texto(o.anotacao.texto, float(o.anotacao.altura_texto)) * mm
        for b in blocos:
            if {m for o in b for m in _MARCAS_NO_TEXTO.findall(o.anotacao.texto)} == {marca} \
                    and e_do_ferro(doc, obj, b, mesmos, lances, so_com_lance=True):
                saida.append(b)
    return saida


def textos_da_chamada(doc, antes_obj, depois_obj, atuais: dict | None = None) -> dict:
    """A chamada com a posição, a quantidade e a bitola novas do ferro: {id: objeto depois}. Só muda o texto que dizia o
    valor de antes; a quantidade do ferro com faixa é da `textos_da_faixa`. As palavras seguintes da linha andam o que
    o texto alargou."""
    from estructo.desenho.fonte_romans import largura_do_texto
    fa, fb = antes_obj.ferro, depois_obj.ferro
    if not fa.marca or not fb.marca:
        return {}
    # (padrão com o valor de antes no grupo 1, valor novo); a linha é lida inteira, para o «6» só contar como quantidade
    # antes do «N1» e o «10» como bitola depois do «ø»
    trocas = []
    ma, mb = int(fa.marca), int(fb.marca)
    if fa.faixa is None and fb.faixa is None and int(fa.quantidade) != int(fb.quantidade):
        trocas.append((rf"^({int(fa.quantidade)})(?=\s*N{ma}\b)", str(int(fb.quantidade))))
    if ma != mb:
        trocas.append((rf"\bN({ma})\b", str(mb)))
    if abs(float(fa.bitola) - float(fb.bitola)) > 1e-9:
        trocas.append((rf"ø\s*({re.escape(_texto_bitola(float(fa.bitola)))})(?!\d|[.,]\d)", _texto_bitola(float(fb.bitola))))
    if not trocas:
        return {}
    mm, saida = float(doc.escala) / 1000.0, {}
    for linha in linhas_da_chamada(doc, antes_obj, atuais):
        texto = " ".join(o.anotacao.texto for o in linha)
        achados = sorted(((m.start(1), m.end(1), novo) for padrao, novo in trocas for m in re.finditer(padrao, texto)),
                         reverse=True)
        novas, fim = [], len(texto)
        for o in reversed(linha):
            tx, ini = o.anotacao.texto, fim - len(o.anotacao.texto)
            for a, b, novo in achados:
                if ini <= a and b <= fim:
                    tx = tx[:a - ini] + novo + tx[b - ini:]
            novas.insert(0, tx)
            fim = ini - 1
        ang = float(linha[0].anotacao.angulo)
        anda = 0.0
        for o, tx in zip(linha, novas):
            if tx != o.anotacao.texto or anda:
                d = copy.deepcopy(o)
                d.anotacao.texto = tx
                x, y = map(float, o.anotacao.pontos[0])
                d.anotacao.pontos = [(x + math.cos(ang) * anda, y + math.sin(ang) * anda)]
                saida[o.id] = d
                alt = float(o.anotacao.altura_texto)
                anda += (largura_do_texto(tx, alt) - largura_do_texto(o.anotacao.texto, alt)) * mm
    return saida
