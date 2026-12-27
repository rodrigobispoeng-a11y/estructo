"""TK.4d: a posição de um detalhe com outra forma, com outras barras em cada faixa, ou nova, quando a mudança vem de fora do editor. Sem Qt.

Como em `posicao_inteira`, as funções mudam o `doc` recebido, que é uma cópia, e recusam o que o desenho não pode mostrar.
"""
from __future__ import annotations

import copy
import math
import re

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import ferros as fe
from estructo.desenho import forma_ferro as ff
from estructo.desenho import pecas_do_ferro as pf
from estructo.desenho import posicao_inteira as pi
from estructo.desenho.folha import na_folha
from estructo.desenho.forma_no_desenho import no_desenho

PERTO_MM = 9.0            # mm de papel: a medida do trecho fica junto dele
IGUAL = 0.020             # m: a mesma barra noutra vista, pela medida externa ou pelo eixo
FOLGA_NOVA_MM = 14.0      # mm de papel: da posição nova ao que está acima dela
_INTEIRO = re.compile(r"^\d+$")


# --- forma e comprimento ----------------------------------------------------------------------------------------------
def trocar_forma(doc, ident: str, pontos: list, i: int) -> None:
    """O ferro com os vértices `pontos`; o vértice j de antes é o j + i de agora. As medidas dos trechos, a chamada, o «C=», as cotas das pontas e a
    mesma barra nas outras vistas do detalhe acompanham."""
    o = next(q for q in doc.objetos if q.id == ident)
    f = o.ferro
    if f.fechada or fdz.e_estribo(f) or f.ganchos_no_eixo:
        raise cd.ComandoRecusado("a forma do estribo sai das medidas da peça; mude no detalhe")
    if f.arcos is not None and (i or len(pontos) != len(f.pontos)):
        raise cd.ComandoRecusado("a barra tem curvas próprias no desenho; mude no detalhe")
    depois = copy.deepcopy(o)
    g = depois.ferro
    g.pontos = [tuple(p) for p in pontos]
    if g.comprimento_cm is not None:
        delta = cd._eixo_m(g) - cd._eixo_m(f)
        somas = [sum(t.medida_cm for t in ff.trechos(q)) for q in (f, g)]
        if abs(somas[0] - f.comprimento_cm) <= 1.0:             # o C da aplicação é a soma das medidas escritas
            g.comprimento_cm = max(1, round(f.comprimento_cm + somas[1] - somas[0]))
        else:                                               # como no editor: o C da aplicação anda com a medida
            g.comprimento_cm = max(1, round(f.comprimento_cm + 100.0 * delta))
    if len(g.pontos) == len(f.pontos):
        cd._chamada_propria_no_meio(f, g)
    erros = fdz.validar_ferro(g)
    if erros:
        raise cd.ComandoRecusado("; ".join(erros))
    medidas = _medidas(doc, o, depois, i)
    vistas = _outras_vistas(doc, o, depois, i)
    textos = [e for e in cd._textos_do_ferro(doc, o, depois) if e.id not in medidas]
    dif = cd._com_vinculo(doc, cd._com_pecas(doc, f"Forma de N{f.marca}", cd.EntradaDocumento(ident, antes=copy.deepcopy(o), depois=depois), textos))
    cd.HistoricoDocumento(doc).executar(dif)
    trocas = {**vistas, **medidas}
    doc.objetos = [trocas.get(q.id, q) for q in doc.objetos if trocas.get(q.id, q) is not None]
    doc.objetos += [q for k, q in medidas.items() if k.startswith("+")]


def _meio(pts, k: int) -> tuple:
    return (pts[k][0] + pts[k + 1][0]) / 2, (pts[k][1] + pts[k + 1][1]) / 2


def _ate_o_trecho(p, a, b) -> float:
    d = math.dist(a, b)
    t = min(max(((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / d ** 2, 0.0), 1.0) if d > 0 else 0.0
    return math.dist(p, (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))


def _medidas(doc, antes, depois, i: int) -> dict:
    """{id: texto depois, ou None se sai}: as medidas dos trechos escritas à parte. O trecho novo ganha a dele («+k»), se os outros têm."""
    from estructo.desenho.fonte_romans import largura_do_texto
    if antes.ferro.cotas_trechos:
        return {}
    mm = float(doc.escala) / 1000.0
    velhos, novos = ff.trechos(antes.ferro), ff.trechos(depois.ferro)
    pa, pb = antes.ferro.pontos, depois.ferro.pontos
    livres = {}
    for o in pf._mesmo_conjunto(doc, antes):
        an = o.anotacao
        if an is not None and an.tipo == "Texto" and an.pontos and _INTEIRO.match((an.texto or "").strip()):
            ang, w, h = float(an.angulo), largura_do_texto(an.texto, float(an.altura_texto)) * mm / 2, float(an.altura_texto) * mm / 2
            x, y = map(float, an.pontos[0])
            livres[o.id] = o, (x + w * math.cos(ang) - h * math.sin(ang), y + w * math.sin(ang) + h * math.cos(ang))
    saida, achadas = {}, {}
    for t in sorted(velhos, key=lambda t: -t.medida_cm):
        a, b = pa[t.indice], pa[t.indice + 1]
        cands = [(_ate_o_trecho(c, a, b) + 0.2 * math.dist(c, _meio(pa, t.indice)), k) for k, (o, c) in livres.items()
                 if abs(int(o.anotacao.texto) - t.medida_cm) <= 1.0 and _ate_o_trecho(c, a, b) <= PERTO_MM * mm]
        if not cands:
            continue
        k = min(cands)[1]
        o, _c = livres.pop(k)
        achadas[t.indice] = o
        j = t.indice + i
        if not 0 <= j < len(novos):
            saida[k] = None
            continue
        n = copy.deepcopy(o)
        ma, mb = _meio(pa, t.indice), _meio(pb, j)
        if abs(novos[j].medida_cm - t.medida_cm) > 0.05:
            n.anotacao.texto = f"{int(o.anotacao.texto) + round(novos[j].medida_cm - t.medida_cm):d}"      # com o arredondamento que o detalhe usa
        n.anotacao.pontos = [(x + mb[0] - ma[0], y + mb[1] - ma[1]) for x, y in n.anotacao.pontos]
        saida[k] = n
    tem = {t.indice + i for t in velhos}
    formato = fdz.formato_dos_ferros(doc)
    if achadas or (formato == fdz.FORMATO_TQS and len(pa) == 2):
        modelo = next(iter(achadas.values()), None) or _texto_da_posicao(doc, antes)
        for t, r in zip(novos, fdz.textos_das_cotas(depois.ferro, float(doc.escala))):
            if modelo is None or t.indice in tem and not (len(pa) == 2 and not achadas):
                continue
            n = copy.deepcopy(modelo)
            alt, ang = float(n.anotacao.altura_texto), float(r.angulo)
            w = largura_do_texto(r.texto, alt) * mm / 2
            n.id, n.anotacao.texto, n.anotacao.angulo = dd._novo_id(), r.texto, r.angulo
            n.anotacao.pontos = [(r.pontos[0][0] - w * math.cos(ang), r.pontos[0][1] - w * math.sin(ang))]
            saida[f"+{t.indice}"] = n
    return saida


def _texto_da_posicao(doc, obj):
    return next((o for o in pf._mesmo_conjunto(doc, obj) if o.anotacao is not None and o.anotacao.tipo == "Texto"
                 and (o.anotacao.texto or "").strip() == f"N{obj.ferro.marca}"), None)


def _outras_vistas(doc, antes, depois, i: int) -> dict:
    """{id: primitiva depois}: a barra desenhada em linhas no corte e na planta. Vale a de mesmos trechos ou, reta, a que está no alinhamento da
    estendida; se outra posição tem a mesma forma, a que fica com a medida mais parecida."""
    k = float(antes.ferro.ampliacao or 1.0)
    pa = [(x / k, y / k) for x, y in antes.ferro.pontos]
    pb = [(x / k, y / k) for x, y in depois.ferro.pontos]
    outras = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.marca != antes.ferro.marca and not fdz.e_estribo(o.ferro)]
    saida = {}
    for o in doc.objetos:
        p = o.primitiva
        if p is None or p.tipo not in ("Linha", "Polilinha") or p.fechada:
            continue
        q = [tuple(map(float, c)) for c in p.pontos]
        if len(q) == 2:
            novo = _na_planta(q, pa, pb, i) if len(antes.ferro.pontos) == len(depois.ferro.pontos) else None
        elif len(q) == len(pa) and (d := _diferenca(q, pa)) <= IGUAL and all(
                _diferenca(q, [(x / (f.ampliacao or 1.0), y / (f.ampliacao or 1.0)) for x, y in f.pontos]) >= d for f in outras):
            novo = _levada(q, pa, pb)
        else:
            continue
        if novo is not None:
            saida[o.id] = n = copy.deepcopy(o)
            n.primitiva.pontos = novo
    return saida


def _diferenca(q, p) -> float:
    if len(q) != len(p):
        return math.inf
    a, b = ([math.dist(u, v) for u, v in zip(r, r[1:])] for r in (q, p))
    return min(max(abs(x - y) for x, y in zip(a, c)) for c in (b, b[::-1]))


def _levada(q, pa, pb) -> list | None:
    """A vista `q` da barra com a mesma mudança de `pa` para `pb`."""
    try:
        novo, _i = no_desenho([(1000.0 * x, 1000.0 * y, 0.0) for x, y in pa], [(1000.0 * x, 1000.0 * y, 0.0) for x, y in pb], q)
    except cd.ComandoRecusado:
        return None
    return novo


def _na_planta(q, pa, pb, i: int) -> list | None:
    k = max(range(len(pa) - 1), key=lambda j: math.dist(pa[j], pa[j + 1]))
    if not 0 <= k + i < len(pb) - 1:
        return None
    a, b = pa[k], pa[k + 1]
    d = math.dist(a, b)
    u = (b[0] - a[0]) / d, (b[1] - a[1]) / d

    def t(p):
        return (p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1]
    s = [t(p) for p in q]
    atravessado = abs((q[1][0] - q[0][0]) * -u[1] + (q[1][1] - q[0][1]) * u[0])
    vira = s[0] > s[1]
    if atravessado > 1e-4 or max(abs(x - y) for x, y in zip(sorted(s), (0.0, d))) > IGUAL:
        return None
    anda = [t(pb[k + i]), t(pb[k + i + 1]) - d]
    if vira:
        anda = anda[::-1]
    return [(p[0] + u[0] * v, p[1] + u[1] * v) for p, v in zip(q, anda)]


# --- as faixas da posição -----------------------------------------------------------------------------------------------
def faixas_em_fila(ferros: list) -> list:
    """Os ferros com faixa, na ordem em que as faixas se seguem no desenho (para a direita ou para cima)."""
    if any(o.ferro.faixa is None or o.ferro.grupos != 1 or o.ferro.por_nervura for o in ferros):
        raise cd.ComandoRecusado("a posição não tem uma faixa simples no desenho")
    pontas = [sorted((tuple(map(float, o.ferro.faixa[0])), tuple(map(float, o.ferro.faixa[1])))) for o in ferros]
    a, b = min(p[0] for p in pontas), max(p[1] for p in pontas)
    d = math.dist(a, b)
    if d < 1e-9 or any(abs((b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])) / d > 1e-3 for p in pontas for q in p):
        raise cd.ComandoRecusado("as faixas da posição não estão em fila no desenho; mude no detalhe")
    ordem = sorted(range(len(ferros)), key=lambda k: math.dist(a, pontas[k][0]))
    return [ferros[k] for k in ordem]


LEVADA = 0.015             # m: o estribo e o grampo da mesma faixa andaram juntos
DIFERENTES = "a linha da faixa no desenho é de mais de uma posição, e elas não mudaram igual"


def mover_limites(doc, ident: str, inicio: float, fim: float, levadas: dict | None = None) -> None:
    """As pontas da faixa andam `inicio` e `fim` (m, para a direita ou para cima), com os traços e os textos dela.

    A faixa de outra posição na mesma linha (o estribo e o grampo do pilar) vai junto no editor, que recontaria as barras dela. Com `levadas`, ela volta
    ao que era e fica guardada ali {id: pontas}, até a vez dela, que tem de ser igual."""
    if levadas is not None and ident in levadas:
        f, (a, b) = next(o for o in doc.objetos if o.id == ident).ferro, levadas.pop(ident)
        p, q = sorted(tuple(map(float, v)) for v in f.faixa[:2])
        if any(abs(math.dist(u, v) - abs(w)) > LEVADA for u, v, w in zip((p, q), sorted((a, b)), (inicio, fim))):
            raise cd.ComandoRecusado(DIFERENTES)
        f.faixa = [a, b, *f.faixa[2:]]
        return
    antes = {o.id: (list(o.ferro.faixa), o.ferro.quantidade) for o in doc.objetos if o.ferro is not None and o.ferro.faixa and o.id != ident and not o.ferro.vinculo}
    f = next(o for o in doc.objetos if o.id == ident).ferro
    a, b = (tuple(map(float, p)) for p in f.faixa[:2])
    k = 0 if a <= b else 1                                  # a ponta de onde a faixa começa, na ordem de `faixas_em_fila`
    d = math.dist(a, b)
    if d < 1e-9 or d + fim - inicio <= 1e-6:
        raise cd.ComandoRecusado("a faixa ficaria sem comprimento")
    u = [(q - p) / d * (1 if k == 0 else -1) for p, q in zip(a, b)]
    anda = {k: inicio, 1 - k: fim}
    for ponta in sorted(anda, key=lambda j: (anda[j] > 0) == (j == k)):         # primeiro a que aumenta a faixa
        if abs(anda[ponta]) > 1e-9:
            f = next(o for o in doc.objetos if o.id == ident).ferro
            p = tuple(map(float, f.faixa[ponta]))
            alvo = (p[0] + u[0] * anda[ponta], p[1] + u[1] * anda[ponta])
            cd.HistoricoDocumento(doc).executar(cd.mover_vertice(doc, ident, len(f.pontos) + ponta, alvo))
    for o in doc.objetos if levadas is not None else ():
        if o.id in antes and any(math.dist(tuple(map(float, p)), tuple(map(float, q))) > 1e-6 for p, q in zip(o.ferro.faixa, antes[o.id][0][:2])):
            levadas[o.id] = tuple(tuple(map(float, p)) for p in o.ferro.faixa[:2])
            o.ferro.faixa, o.ferro.quantidade = antes[o.id]


def trocar_faixas(doc, marca: int, novas: dict[str, tuple[int, float]], juntas: set[int], limites: dict[str, tuple[float, float]] | None = None,
                  levadas: dict | None = None) -> dict[str, str]:
    """As faixas `novas` {id do ferro: (quantidade, espaçamento em m)} da posição, com os textos de cada uma. `limites`: {id: quanto as pontas da
    faixa andaram, em m}. `levadas`: de `mover_limites`. `juntas`: as posições que mudam agora; a
    chamada que também é de outra é recusada. Devolve as chamadas comuns que mudaram."""
    textos = {o.id: o.anotacao.texto for o in doc.objetos if o.anotacao is not None}
    todas = [o for o in pi.ferros_da_posicao(doc, marca) if not o.ferro.vinculo]
    total = sum(fdz.quantidade_total(o.ferro) for o in todas)
    for ident, pontas in (limites or {}).items():
        mover_limites(doc, ident, *pontas, levadas)
    for ident, (n, s) in novas.items():
        f = next(o for o in doc.objetos if o.id == ident).ferro
        antes = float(fdz.faixa_de(f).espacamento)
        for _ in range(2):                                  # como em `trocar_distribuicao`: a 2ª vez põe os que são de fato
            cd.HistoricoDocumento(doc).executar(cd.editar_ferro(doc, ident, faixa=[f.faixa[0], f.faixa[1], float(s), int(n)]))
        depois = next(o for o in doc.objetos if o.id == ident).ferro
        if fdz.quantidade_total(depois) != n:
            raise cd.ComandoRecusado("a faixa do desenho não aceita essa quantidade")
        _espacamento_do_croqui(doc, marca, depois, antes, s)
    agora = sum(fdz.quantidade_total(o.ferro) for o in pi.ferros_da_posicao(doc, marca) if not o.ferro.vinculo)
    if len(todas) > 1 and agora != total:
        pi._reescrever(doc, {marca}, pi._QUANTOS, total, agora)
    comuns, chaves = {}, {f"N{m}" for m in juntas}
    for o in doc.objetos:
        if o.anotacao is None or o.id not in textos or o.anotacao.texto == textos[o.id]:
            continue
        donas = set(cd.chaves_do_conjunto(o)) - {f"N{marca}"}
        if donas:
            if donas - chaves:
                raise pi.ChamadaComum(f"N{marca}", donas - chaves)
            comuns[o.id] = o.anotacao.texto
    return comuns


def chamadas_do_trecho_comum(doc, marcas: set[int]) -> dict[str, str]:
    """{id: texto} das chamadas de duas posições das `marcas` em que uma continua além da outra (o estribo do pilar desce na fundação, e o grampo não):
    a do trecho comum tem a quantidade da mais curta, e a do resto, as outras barras da mais longa."""
    faixas = [o for o in doc.objetos if o.ferro is not None and o.ferro.faixa and o.ferro.marca in marcas and not o.ferro.vinculo]
    mm, saida = float(doc.escala) / 1000.0, {}
    for longa in faixas:
        a, b = (tuple(map(float, p)) for p in longa.ferro.faixa[:2])
        d = math.dist(a, b)
        if d < 1e-9:
            continue
        tn = pf._tn(a, ((b[0] - a[0]) / d, (b[1] - a[1]) / d))
        for curta in faixas:
            pontas = [tn(tuple(map(float, p))) for p in curta.ferro.faixa[:2]]
            if curta.ferro.marca == longa.ferro.marca or any(abs(n) > 1e-3 or not -1e-3 <= t <= d + 1e-3 for t, n in pontas) or math.dist(*curta.ferro.faixa[:2]) > d - 1e-3:
                continue
            duas, uma = {f"N{longa.ferro.marca}", f"N{curta.ferro.marca}"}, {f"N{longa.ferro.marca}"}
            q, r = fdz.quantidade_total(longa.ferro), fdz.quantidade_total(curta.ferro)
            for o in doc.objetos:
                donas = set(cd.chaves_do_conjunto(o))
                if o.anotacao is None or o.anotacao.tipo != "Texto" or not o.anotacao.pontos or donas not in (duas, uma):
                    continue
                t, n = tn(tuple(map(float, o.anotacao.pontos[0])))
                if abs(n) > pf.FAIXA_TEXTO_PERTO_MM * mm or not -5 * mm <= t <= d + 5 * mm:
                    continue
                texto = (o.anotacao.texto or "").strip()
                if _INTEIRO.match(texto):
                    saida[o.id] = str(r if donas == duas else q - r)
                elif donas == uma and pi._ESPACO.fullmatch(texto):
                    saida[o.id] = f"C/{fe.texto_bitola(100.0 * float(longa.ferro.faixa[2]))}"
    return saida


def textos_de(doc) -> dict[str, tuple]:
    """{id: (texto, ponto)}, para `abrir_linhas`."""
    return {o.id: (o.anotacao.texto, tuple(map(float, o.anotacao.pontos[0]))) for o in doc.objetos
            if o.anotacao is not None and o.anotacao.tipo == "Texto" and o.anotacao.pontos and o.anotacao.texto}


def abrir_linhas(doc, antes: dict[str, tuple], pelo_fim=()) -> None:
    """As palavras da linha em que uma mudou de largura guardam os espaços entre elas. A linha cresce para a frente; a de `pelo_fim`, para trás."""
    from estructo.desenho.fonte_romans import largura_do_texto
    mm, linhas = float(doc.escala) / 1000.0, {}
    for o in doc.objetos:
        if o.id not in antes or o.anotacao is None:
            continue
        a, ang = o.anotacao, float(o.anotacao.angulo)
        x, y = antes[o.id][1]
        if tuple(map(float, a.pontos[0])) != (x, y):        # já refeita e centrada na faixa
            continue
        t, n = x * math.cos(ang) + y * math.sin(ang), y * math.cos(ang) - x * math.sin(ang)
        largura = [largura_do_texto(q, float(a.altura_texto)) * mm for q in (antes[o.id][0], a.texto)]
        linhas.setdefault((cd.chaves_do_conjunto(o), round(ang, 4), round(n, 3)), []).append((t, *largura, o))
    for (donas, ang, _n), palavras in linhas.items():
        if not donas:
            continue
        palavras.sort(key=lambda p: p[0])
        grupos = [[palavras[0]]]
        for p, q in zip(palavras, palavras[1:]):
            if q[0] - p[0] - p[1] > cd.ESPACO_PALAVRAS_MM * mm:
                grupos.append([])
            grupos[-1].append(q)
        for g in grupos:
            cresce = [depois - era for _t, era, depois, _o in g]
            anda = -sum(cresce) if any(o.id in pelo_fim for *_r, o in g) else 0.0
            for (_t, _era, _depois, o), c in zip(g, cresce):
                if abs(anda) > 1e-9:
                    x, y = map(float, o.anotacao.pontos[0])
                    o.anotacao.pontos = [(x + anda * math.cos(ang), y + anda * math.sin(ang))]
                anda += c


def _espacamento_do_croqui(doc, marca: int, f, antes: float, depois: float) -> None:
    """O «C/12» do croqui do lance, que o editor não refaz: o do bloco de texto da posição na altura da faixa em pé."""
    (x0, y0), (x1, y1) = (tuple(map(float, p)) for p in f.faixa[:2])
    if abs(x1 - x0) > 1e-6 or abs(antes - depois) < 1e-9:
        return
    por_id = {o.id: o for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto" and o.anotacao.pontos and o.anotacao.texto}
    feitos = set()
    for o in list(por_id.values()):
        if o.anotacao.texto.strip() != f"N{marca}" or not min(y0, y1) <= float(o.anotacao.pontos[0][1]) <= max(y0, y1):
            continue
        for k in cd.bloco_do_texto(doc, o.id):
            q = por_id.get(k)
            if q is None or k in feitos or set(cd.chaves_do_conjunto(q)) - {f"N{marca}"}:
                continue
            m = pi._ESPACO.search(q.anotacao.texto)
            if m and abs(float(m.group(2).replace(",", ".")) - 100.0 * antes) <= 0.051:
                feitos.add(k)
                valor = f"{round(100.0 * depois, 1):g}"
                q.anotacao.texto = pi._ESPACO.sub(lambda r: r.group(1) + (valor.replace(".", ",") if "," in r.group(2) else valor), q.anotacao.texto)


# --- posição nova -------------------------------------------------------------------------------------------------------
def ultima_marca(docs) -> int:
    return max((int(o.ferro.marca or 0) for d in docs for o in d.objetos if o.ferro is not None), default=0)


def acrescentar(doc, marca: int, eixo: list, bitola: float, aco: str, quantidade: int, espacamento: float | None, estribo: bool) -> None:
    """A barra estendida com as medidas e a chamada, abaixo do detalhe; `eixo`: os vértices no plano dela, em m."""
    if not any(abs(b - bitola) < 1e-6 for b in fe.BITOLAS.get(aco, ())):
        raise cd.ComandoRecusado(f"ø {bitola:g} não é bitola do CA-{aco[:2]}")
    ferro = fdz.Ferro(pontos=[tuple(p) for p in eixo], bitola=float(bitola), aco=aco, uso="estribo" if estribo else "longitudinal", marca=marca,
                      tipo="estribo" if estribo else "generico", quantidade=int(quantidade), espacamento_chamada=espacamento, cotas_trechos=True)
    erros = fdz.validar_ferro(ferro)
    if erros:
        raise cd.ComandoRecusado("; ".join(erros))
    modelo = next((o for o in doc.objetos if o.ferro is not None), None)
    por_abaixo(doc, dd.ObjetoDesenho(modelo.nivel if modelo is not None else doc.niveis[0].numero, ferro=ferro, conjunto=f"N{marca}"))


def por_abaixo(doc, novo) -> None:
    """O ferro `novo` no desenho, abaixo do que já está nele."""
    mm, ferro = float(doc.escala) / 1000.0, novo.ferro
    caixa = dd.caixa(na_folha(doc))                         # sem as notas e a tabela, que não vão à prancha
    if caixa is not None:
        xs, ys = [p[0] for p in ferro.pontos], [p[1] for p in ferro.pontos]
        esquerda = min((x for o in doc.objetos if o.ferro is not None for x, _y in o.ferro.pontos), default=caixa[0])
        dx, dy = esquerda - min(xs), caixa[1] - FOLGA_NOVA_MM * mm - max(ys)
        ferro.pontos = [(round(x + dx, 5), round(y + dy, 5)) for x, y in ferro.pontos]
    doc.objetos.append(novo)


def redesenhar(doc, marca: int, eixo: list, estribo: bool) -> None:
    """A posição que só tem a barra estendida, com outra forma, no mesmo canto."""
    f = next(o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.marca == marca)
    dx, dy = min(p[0] for p in f.pontos) - min(p[0] for p in eixo), max(p[1] for p in f.pontos) - max(p[1] for p in eixo)
    f.pontos, f.comprimento_cm, f.arcos = [(round(x + dx, 5), round(y + dy, 5)) for x, y in eixo], None, None
    f.uso, f.tipo = ("estribo", "estribo") if estribo else ("longitudinal", "generico")
    erros = fdz.validar_ferro(f)
    if erros:
        raise cd.ComandoRecusado("; ".join(erros))
