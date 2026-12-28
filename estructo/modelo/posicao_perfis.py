"""MET.32: a posição do perfil de aço em relação à linha lançada (de que lado fica, giro, deslocamentos e pontas), como no Tekla. Sem Qt.

A barra em qualquer posição guarda tudo nos campos dela. A viga e o pilar do pavimento usam o que já tinham: na viga, o alinhamento, a
excentricidade e o rebaixo; no pilar, o ponto de inserção e o ângulo. Os lados são os de quem olha do início para o fim da linha; na peça de
prumo, os da planta. A linha não muda.
"""
from __future__ import annotations

import math

from estructo.modelo import barras_metalicas as bm

GIRO = "angulo"
CAMPOS = (*bm.POSICAO, GIRO)
DA_VIGA = ("pos_plano", "pos_altura", "desloc_lateral", "desloc_altura")
DO_PILAR = ("pos_plano", "pos_altura", GIRO)
EM_CIMA, EMBAIXO, A_DIREITA, A_ESQUERDA = "Em cima", "Embaixo", "À direita", "À esquerda"
LADOS = {EM_CIMA: ("pos_altura", "desloc_altura", bm.ACIMA, 1.0), EMBAIXO: ("pos_altura", "desloc_altura", bm.ABAIXO, -1.0),
         A_DIREITA: ("pos_plano", "desloc_lateral", bm.DIREITA, 1.0), A_ESQUERDA: ("pos_plano", "desloc_lateral", bm.ESQUERDA, -1.0)}
ALCANCE = 1.0                    # m: folga entre a linha e o apoio além da qual as peças não se encontram
_ALINHAMENTO = {bm.MEIO: "Eixo", bm.DIREITA: "Face superior", bm.ESQUERDA: "Face inferior"}
_NA_VIGA = {v: k for k, v in _ALINHAMENTO.items()}
_SINAL = {bm.MEIO: 0, bm.DIREITA: 1, bm.ACIMA: 1, bm.ESQUERDA: -1, bm.ABAIXO: -1}
_CANTO = {(0, 0): "Centro", (1, 1): "Canto 1", (-1, 1): "Canto 2", (-1, -1): "Canto 3", (1, -1): "Canto 4"}
_DO_CANTO = {v: k for k, v in _CANTO.items()}


def pecas(edificio, ids) -> list[tuple[str, object]]:
    """(tipo, peça) dos perfis de aço em `ids`."""
    from estructo.modelo import grupos_de_perfis as gp
    ids = set(ids)
    return [(t, x) for t, x in gp.pecas(edificio) if x.id in ids and gp.de_aco(x)]


def campos_de(edificio, tipo: str, x) -> tuple[str, ...]:
    """O que se ajusta na peça; vazio na barra que a macro prende."""
    from estructo.modelo import conjuntos_metalicos as cj
    if tipo == "Viga":
        return DA_VIGA
    if tipo == "Pilar":
        return DO_PILAR
    macro = cj.da_barra(edificio, x.id)
    if macro is None:
        return CAMPOS
    from estructo.modelo import encosto_longarinas as el
    if macro.tipo in (cj.FECHAMENTO, cj.ABERTURA) and el.manda(macro, edificio.conjuntos_metalicos):
        return ()                                           # AS.9e
    return () if macro.tipo in (cj.TESOURA, cj.PILAR) else tuple(bm.POSICAO)        # o giro é o que a macro calcula


def _virar(a: int, b: int, quartos: int) -> tuple[int, int]:
    for _k in range(quartos % 4):
        a, b = -b, a
    return a, b


def estado(tipo: str, x) -> dict:
    """Os campos da posição de uma peça, na mesma leitura para os três tipos."""
    if tipo == "BarraMetalica":
        return {c: getattr(x, c) for c in CAMPOS}
    base = {**bm.POSICAO, GIRO: getattr(x, "angulo", 0.0)}
    if tipo == "Viga":
        # a face de cima está a `dfs` abaixo da linha: das três leituras iguais, a de menor deslocamento
        meio = (bm.MEIO, -x.dfs - x.h / 2)
        base["pos_altura"], base["desloc_altura"] = min(((bm.ABAIXO, -x.dfs), meio, (bm.ACIMA, -x.dfs - x.h)), key=lambda t: round(abs(t[1]), 9))
        base["pos_plano"], base["desloc_lateral"] = _NA_VIGA[x.alinhamento], -x.excentricidade
    else:
        a, b = _virar(*_DO_CANTO.get(x.insercao, (0, 0)), round(x.angulo / (math.pi / 2)))
        base["pos_plano"] = {0: bm.MEIO, 1: bm.DIREITA, -1: bm.ESQUERDA}[a]
        base["pos_altura"] = {0: bm.MEIO, 1: bm.ACIMA, -1: bm.ABAIXO}[b]
    return {c: v + 0.0 if isinstance(v, float) else v for c, v in base.items()}


def ler(edificio, ids) -> dict:
    """{campo: valor} do que se ajusta nas peças de `ids`; None quando elas diferem. Vazio quando nada se ajusta."""
    saida: dict = {}
    for tipo, x in pecas(edificio, ids):
        agora = estado(tipo, x)
        for c in campos_de(edificio, tipo, x):
            igual = c not in saida or saida[c] == agora[c] or isinstance(agora[c], float) and saida[c] is not None and abs(saida[c] - agora[c]) < 1e-9
            saida[c] = agora[c] if igual else None
    return saida


def _entorta_repeticao(edificio, x) -> bool:
    """Numa repetição em que a viga é inclinada, só uma das pontas acompanha o rebaixo do tipo."""
    from estructo.modelo import pavimento_tipo as pt
    pav = next(p for p in edificio.pavimentos if any(v.id == x.id for v in p.vigas))
    proprios = [v for k in range(1, pav.repeticoes + 1) if (v := x.excecoes.get(pt.chave(pav.id, k)))]
    return any(("dfs" in v) != ("dfs_fim" in v) and v.get("dfs_fim", x.dfs_fim) is not None for v in proprios)


def _na_viga(edificio, x, novo: dict) -> dict:
    do_topo = {bm.ABAIXO: 0.0, bm.MEIO: x.h / 2, bm.ACIMA: x.h}[novo["pos_altura"]]
    dfs = round(-(novo["desloc_altura"] + do_topo), 9) + 0.0
    if abs(dfs - x.dfs) > 1e-9 and _entorta_repeticao(edificio, x):
        from estructo.modelo import comandos as cm
        raise cm.ComandoRecusado(f"{x.nome}: uma repetição do pavimento tem só uma das pontas com desnível próprio e mudaria de inclinação")
    saida = {"alinhamento": _ALINHAMENTO[novo["pos_plano"]], "excentricidade": -novo["desloc_lateral"] + 0.0, "dfs": dfs}
    if x.dfs_fim is not None:
        saida["dfs_fim"] = round(x.dfs_fim + dfs - x.dfs, 9) + 0.0
    return saida


def _no_pilar(x, novo: dict) -> dict:
    from estructo.modelo import comandos as cm
    lados = (_SINAL[novo["pos_plano"]], _SINAL[novo["pos_altura"]])
    canto = _CANTO.get(_virar(*lados, -round(novo[GIRO] / (math.pi / 2))))
    if canto is None:
        raise cm.ComandoRecusado(f"{x.nome}: o pilar fica no centro ou num dos quatro cantos do ponto; para outra posição, use Mover")
    return {"insercao": canto, "angulo": novo[GIRO]}


def posicionar(edificio, ids, girar: float = 0.0, lateral: float = 0.0, altura: float = 0.0, **campos):
    """Comando: `campos` (os de `CAMPOS`) passam a valer nas peças de `ids`; `girar` (rad), `lateral` e `altura` (m) somam ao que cada uma tem.
    O que a peça não tem (o giro da viga, as pontas do pilar) fica de fora."""
    from estructo.modelo import comandos as cm
    if estranhos := set(campos) - set(CAMPOS):
        raise cm.ComandoRecusado(f"campos de posição desconhecidos: {', '.join(sorted(estranhos))}")
    if campos.get("pos_plano", bm.MEIO) not in bm.NO_PLANO or campos.get("pos_altura", bm.MEIO) not in bm.NA_ALTURA:
        raise cm.ComandoRecusado("posição do perfil desconhecida")
    pedidos = {*campos, *(c for c, v in ((GIRO, girar), ("desloc_lateral", lateral), ("desloc_altura", altura)) if v)}
    escolha = pecas(edificio, ids)
    if not escolha:
        raise cm.ComandoRecusado("selecione peças em perfil de aço")
    alterados, servem, da_macro = [], 0, False
    for tipo, x in escolha:
        pode = campos_de(edificio, tipo, x)
        da_macro = da_macro or tipo == "BarraMetalica" and len(pode) < len(CAMPOS)
        usa = pedidos & set(pode)
        if not usa:
            continue
        servem += 1
        agora = estado(tipo, x)
        novo = {**agora, **{c: v for c, v in campos.items() if c in usa}}
        for c, soma in ((GIRO, girar), ("desloc_lateral", lateral), ("desloc_altura", altura)):
            if c in usa and soma:
                novo[c] = round(novo[c] + soma, 9) + 0.0
        novo[GIRO] = math.remainder(novo[GIRO], 2 * math.pi) if GIRO in usa else novo[GIRO]
        if tipo == "BarraMetalica":
            mudam = {c: novo[c] for c in usa}
        else:
            mudam = _na_viga(edificio, x, novo) if tipo == "Viga" else _no_pilar(x, novo)
        mudam = {c: v for c, v in mudam.items() if getattr(x, c) != v}
        if mudam:
            alterados += cm.alterar(edificio, x.id, **mudam).alterados
    if not servem:
        if da_macro:
            raise cm.ComandoRecusado("a macro define essa posição; mude a macro ou solte as barras dela antes")
        raise cm.ComandoRecusado("as peças escolhidas não têm esse ajuste: a viga não gira nem avança as pontas, e o pilar se desloca com Mover")
    nome = escolha[0][1].nome if len(escolha) == 1 else f"{len(escolha)} peças"
    return cm.Diferenca(f"Posição de {nome}", edificio.id, alterados=tuple(alterados))


# --- encostar noutra peça -----------------------------------------------------------------------------------------------
def _produto(a, b) -> float:
    return sum(p * q for p, q in zip(a, b))


def _mais_perto(a, b, c, d) -> tuple[tuple, tuple]:
    """Os pontos mais próximos dos segmentos ab e cd (Ericson, *Real-Time Collision Detection*, 5.1.9); nos paralelos, a partir do meio de ab."""
    u, v, w = ([q - p for p, q in zip(*par)] for par in ((a, b), (c, d), (c, a)))
    uu, vv, uv, uw, vw = _produto(u, u), _produto(v, v), _produto(u, v), _produto(u, w), _produto(v, w)
    det = uu * vv - uv * uv
    s = min(1.0, max(0.0, (uv * vw - vv * uw) / det)) if det > 1e-9 * uu * vv else 0.5
    t = min(1.0, max(0.0, (uv * s + vw) / vv))
    s = min(1.0, max(0.0, (uv * t - uw) / uu))
    return tuple(p + s * q for p, q in zip(a, u)), tuple(p + t * q for p, q in zip(c, v))


def _linhas_da_viga(edificio, x, do_lado: bool) -> list[tuple]:
    """[(a, b, do eixo do perfil à linha, a prumo, repetição)] de cada trecho reto da viga, em cada repetição que não tem lugar próprio na direção em que ela
    vai andar. Nessa direção a linha é a lançada, no nível do pavimento; na outra, é o eixo do perfil."""
    from estructo.geometria.solidos import _desnivel_auxiliar
    from estructo.modelo import comandos as cm
    from estructo.modelo import pavimento_tipo as pt

    def lugar(v) -> tuple:
        return (v.pontos, v.alinhamento, v.excentricidade) if do_lado else (v.pontos, v.dfs, v.dfs_fim)
    pav = next(p for p in edificio.pavimentos if any(v.id == x.id for v in p.vigas))
    s = [0.0]
    for p, q in zip(x.pontos, x.pontos[1:]):
        s.append(s[-1] + math.dist(p, q))
    if s[-1] < bm.COMPRIMENTO_MINIMO:
        raise cm.ComandoRecusado(f"{x.nome}: a viga não tem comprimento")
    saida = []
    for inst in edificio.instancias_de(pav.id):
        v = pt.ler(x, pav.id, inst.indice)
        if lugar(v) != lugar(x):
            continue
        cai = 0.0 if v.dfs_fim is None else (v.dfs_fim - v.dfs) / s[-1]
        nivel, desce = inst.cota - _desnivel_auxiliar(edificio, pav.id, v), v.dfs + v.h / 2 * math.hypot(1.0, cai)
        agora = estado("Viga", v)
        ao_lado = agora["desloc_lateral"] + _SINAL[agora["pos_plano"]] * v.b / 2
        pontos = [(*p, nivel - cai * d) for p, d in zip(v.pontos, s)]
        for p, q in zip(pontos, pontos[1:]):
            if math.dist(p, q) > 1e-6:
                anda = (0.0, 0.0, -desce) if do_lado else [ao_lado * c for c in bm.quadro_da_posicao(p, q)[0]]
                saida.append((*(tuple(c + d for c, d in zip(r, anda)) for r in (p, q)), 0.0 if do_lado else desce, inst.indice))
    if not saida:
        raise cm.ComandoRecusado(f"{x.nome}: cada repetição do pavimento tem a posição própria da viga; mude nelas")
    return saida


def _no_plano_a_prumo(a, b, faces) -> list[float]:
    """m, a prumo, da reta ab aos cantos do corte da peça pelo plano a prumo que passa por ela, só entre a e b. Vazio: ab não passa pela peça."""
    import numpy as np
    comprimento = math.dist(a[:2], b[:2])
    u = np.subtract(b[:2], a[:2]) / comprimento
    saida = []
    for face in faces:
        q = face - np.array(a, float)
        s, fora = q[:, :2] @ u, q[:, :2] @ (-u[1], u[0])
        z = q[:, 2] - (b[2] - a[2]) / comprimento * s
        cortes, cruza = [], []
        for i, j in zip(range(-1, len(q) - 1), range(len(q))):
            if abs(fora[i]) < 1e-9 and abs(fora[j]) < 1e-9:
                cortes.append(((s[i], z[i]), (s[j], z[j])))                             # a aresta corre no plano
            elif (fora[i] < 0.0) != (fora[j] < 0.0):
                k = fora[i] / (fora[i] - fora[j])
                cruza.append((s[i] + k * (s[j] - s[i]), z[i] + k * (z[j] - z[i])))
        cruza.sort()
        cortes += zip(cruza[::2], cruza[1::2])                                          # a face reentrante é cortada em mais de um pedaço
        for (s0, z0), (s1, z1) in cortes:
            if s1 < s0:
                s0, z0, s1, z1 = s1, z1, s0, z0
            if s1 >= -1e-9 and s0 <= comprimento + 1e-9:
                inclina = (z1 - z0) / (s1 - s0) if s1 - s0 > 1e-9 else 0.0
                saida += [z0, z1] if s1 - s0 <= 1e-9 else [z0 + (min(max(c, s0), s1) - s0) * inclina for c in (max(s0, 0.0), min(s1, comprimento))]
    return [float(z) for z in saida]


def _conferir_apoio(edificio, x, prisma, direcao, longe: float):
    """A normal da face do apoio voltada para `direcao`; recusa a peça que está longe ou que corre nessa direção."""
    import numpy as np

    from estructo.modelo import comandos as cm
    ao_longo = prisma.R[:, 0]
    if longe > max(math.hypot(*c) for c in prisma.secao) + ALCANCE:
        raise cm.ComandoRecusado(f"{x.nome}: a peça de apoio não passa perto")
    if any(c.id == prisma.id for c in edificio.chapas_metalicas) and abs(direcao @ ao_longo) > 0.7:
        return math.copysign(1.0, direcao @ ao_longo) * ao_longo                       # a face larga da chapa
    normal = direcao - (direcao @ ao_longo) * ao_longo
    if np.linalg.norm(normal) < 0.2:
        raise cm.ComandoRecusado(f"{x.nome}: a peça de apoio corre na direção escolhida; use outro lado")
    return normal / np.linalg.norm(normal)


def _ate_a_face(edificio, x, linhas, giro: float, prismas, eixo: int, sinal: float) -> float:
    """m, na direção do quadro da peça, da linha até a face do apoio onde as duas se encontram."""
    import numpy as np
    achado = None
    for a, b, desce, _k in linhas:
        for prisma in prismas:
            p, q = _mais_perto(a, b, *(prisma.origem + s * prisma.R[:, 0] for s in (prisma.s0, prisma.s1)))
            longe = math.dist((p[0], p[1], p[2] - desce), q)
            if achado is None or longe < achado[0] - 1e-9:
                achado = longe, p, prisma, bm.quadro_da_posicao(a, b, giro)
    longe, p, prisma, quadro = achado
    direcao = np.array(quadro[eixo]) * sinal
    if getattr(x, "flecha", 0.0):                            # AS.4c: o perfil se afasta no raio que passa pelo encontro
        arco = bm.arco(x)
        s, direcao = arco.abscissa(p), tuple(sinal * c for c in bm.quadro_da_posicao(x.inicio, x.fim, giro)[eixo])
        p, direcao = arco.em(s), np.array(arco.girar(direcao, arco.angulo(s)))
    normal = _conferir_apoio(edificio, x, prisma, direcao, longe)
    face = max(float(np.max(f @ normal)) for f in prisma.faces[:2])
    return (face - float(np.dot(p, normal))) / float(direcao @ normal)


def _copias(edificio, apoio_id: str, prismas) -> list[int]:
    """De que repetição do pavimento é cada prisma da viga de apoio; as outras peças só têm uma cópia."""
    from shapely.geometry import LineString, Point

    from estructo.geometria.solidos import _desnivel_auxiliar
    pav, v = next(((p, v) for p in edificio.pavimentos for v in p.vigas if v.id == apoio_id), (None, None))
    if pav is None or pav.repeticoes <= 1:
        return [0] * len(prismas)
    from estructo.modelo import pavimento_tipo as pt
    vigas = [(inst.cota, pt.ler(v, pav.id, inst.indice)) for inst in edificio.instancias_de(pav.id)]

    def longe(k: int, meio) -> float:
        cota, w = vigas[k]
        cai = 0.0 if w.dfs_fim is None else (w.dfs_fim - w.dfs) * LineString(w.pontos).project(Point(meio[:2]), normalized=True)
        return abs(cota - _desnivel_auxiliar(edificio, pav.id, w) - w.dfs - cai - w.h / 2 - meio[2])
    return [min(range(len(vigas)), key=lambda k: longe(k, (p.caixa[0] + p.caixa[1]) / 2)) for p in prismas]


def _a_prumo(edificio, x, prismas, sinal: float) -> tuple[float, float]:
    """(m a prumo, para cima ou para baixo, da linha da viga até ela só tocar o apoio no meio da mesa; metros a prumo por metro na altura dela)."""
    import numpy as np

    from estructo.modelo import comandos as cm
    linhas = _linhas_da_viga(edificio, x, False)
    cima = np.array(bm.quadro_da_posicao(*linhas[0][:2])[1])
    cortes, copias = [], _copias(edificio, prismas[0].id, prismas)
    for a, b, desce, k in linhas:
        for n, prisma in enumerate(prismas):
            if z := _no_plano_a_prumo(a, b, prisma.faces):
                cortes.append((max(0.0, min(z) + desce, -max(z) - desce), k, n, max(sinal * c for c in z), np.array(bm.quadro_da_posicao(a, b)[1])))
    if cortes:
        longe, k, n, _t, cima = min(cortes, key=lambda c: c[:3])
        _conferir_apoio(edificio, x, prismas[n], cima * sinal, longe)
        return max(c[3] for c in cortes if (c[1], copias[c[2]]) == (k, copias[n])), 1.0 / float(cima[2])
    if cima[2] < 1.0 - 1e-9:
        raise cm.ComandoRecusado(f"{x.nome}: a viga é inclinada e não passa por cima nem por baixo da peça de apoio")
    return _ate_a_face(edificio, x, linhas, 0.0, prismas, 1, sinal), 1.0


def _dobras(prismas) -> list[tuple[bool, bool]]:
    """De cada parte, se o começo e o fim dela continuam noutra parte, com outra direção: ali o apoio dobra, e a peça não segue reta."""
    pontas = [[p.origem + s * p.R[:, 0] for s in (p.s0, p.s1)] for p in prismas]
    return [tuple(any(abs(p.R[:, 0] @ q.R[:, 0]) < 1.0 - 1e-9 and min(math.dist(ponta, c) for c in de_q) < 1e-6 for q, de_q in zip(prismas, pontas))
                  for ponta in de_p) for p, de_p in zip(prismas, pontas)]


def _ate_o_plano(prisma, a, fora, dobra=(False, False)):
    """A peça que o plano por `a`, de normal `fora`, corta, prolongada até o corte mostrar a seção toda quando ele sai pela ponta dela. A face de
    cima do apoio inclinado acaba antes ou depois do eixo, e a mesa da barra que está na ponta ainda pega nela. A ponta em `dobra` fica como é."""
    from dataclasses import replace

    import numpy as np
    n = prisma.R.T @ fora
    onde = np.dot(np.array(a, float) - prisma.origem, fora)
    s = (onde - np.array([*prisma.secao, *prisma.secao1], float) @ n[1:]) / n[0]
    s0, s1 = prisma.s0 if dobra[0] else min(prisma.s0, float(s.min())), prisma.s1 if dobra[1] else max(prisma.s1, float(s.max()))
    n0, n1 = prisma.n0 if dobra[0] else None, prisma.n1 if dobra[1] else None
    if (s0, s1) == (prisma.s0, prisma.s1) or s.max() < prisma.s0 or s.min() > prisma.s1:
        return prisma
    if not prisma.secao1:
        return replace(prisma, s0=s0, s1=s1, n0=n0, n1=n1)
    q0, q1 = np.array(prisma.secao, float), np.array(prisma.secao1, float)
    pontas = [tuple(map(tuple, q0 + (q1 - q0) * (k - prisma.s0) / (prisma.s1 - prisma.s0))) for k in (s0, s1)]
    return replace(prisma, s0=s0, s1=s1, n0=n0, n1=n1, secao=pontas[0], secao1=pontas[1])


def _envolventes(prismas) -> list:
    """Cada trecho do apoio com a caixa da seção no lugar dela; os perfis que correm juntos (a dupla cantoneira) ficam numa caixa só."""
    from dataclasses import replace

    import numpy as np
    juntos: dict = {}
    for q in prismas:
        juntos.setdefault((*np.round(q.origem, 6), *np.round(q.R, 6).flat, round(q.s0, 6), round(q.s1, 6)), []).append(q)

    def caixa(secoes) -> tuple:
        pontos = np.array([c for secao in secoes for c in secao], float)
        if not len(pontos):
            return ()
        (u0, v0), (u1, v1) = pontos.min(0), pontos.max(0)
        return ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
    return [replace(g[0], secao=caixa([q.secao for q in g]), secao1=caixa([q.secao1 for q in g]), vazio=()) for g in juntos.values()]


def _na_faixa(faces, comprimento: float, meia: float) -> list[float]:
    """m, na terceira coordenada, dos cantos do pedaço das faces entre 0 e `comprimento` na primeira e a até `meia` do zero na segunda."""
    import numpy as np
    saida = []
    for q in faces:
        for eixo, lado, limite in ((0, 1.0, comprimento), (0, -1.0, 0.0), (1, 1.0, meia), (1, -1.0, meia)):
            d = lado * q[:, eixo] - limite
            fica = []
            for i, j in zip(range(-1, len(q) - 1), range(len(q))):
                if (d[i] <= 0.0) != (d[j] <= 0.0):
                    fica.append(q[i] + d[i] / (d[i] - d[j]) * (q[j] - q[i]))
                if d[j] <= 0.0:
                    fica.append(q[j])
            q = np.array(fica, float).reshape(-1, 3)
        saida += [float(z) for z in q[:, 2]]
    return saida


def _aparada(linhas, lados, n: int, t: float):
    """O trecho n da viga de eixo quebrado, encurtado ou esticado nas dobras como fica quando ela toda anda `t` para o lado; None: ele some."""
    import numpy as np
    a, b = (np.array(p, float) for p in linhas[n][:2])
    u = (b - a) / math.dist(a[:2], b[:2])                                     # por metro em planta
    pontas = []
    for vizinho, ponta, outra in ((n - 1, 0, 1), (n + 1, 1, 0)):
        anda = 0.0
        if 0 <= vizinho < len(linhas) and linhas[vizinho][3] == linhas[n][3] and math.dist(linhas[vizinho][outra], linhas[n][ponta]) < 1e-6:
            anda = t * float(lados[vizinho] @ u) / max(0.05, 1.0 + float(lados[vizinho] @ lados[n]))
        pontas.append(anda)
    a, b = a + pontas[0] * u, b + pontas[1] * u
    return (a, b) if (b - a) @ u > 1e-6 else None


def _ate_o_conjunto(edificio, x, linhas, giro: float, prismas, eixo: int, sinal: float, ocupa: float, meia: float = 0.0) -> float:
    """m, na direção do quadro da peça, da linha até ela só tocar o apoio no meio da mesa, sem entrar em nenhuma parte dele (D-3392). `ocupa`: o
    que a peça e a folga tomam nessa direção. `meia`: meia altura da peça; a parte do apoio que pega nela sem chegar ao meio também conta (D-4190)."""
    import numpy as np

    from estructo.modelo import comandos as cm
    from estructo.modelo.elementos import Viga
    chapa = any(c.id == prismas[0].id for c in edificio.chapas_metalicas)
    lados = [np.array(bm.quadro_da_posicao(a, b, giro)[eixo]) * sinal for a, b, *_r in linhas]
    dobras = _dobras(prismas)
    trechos = []                                                             # de cada linha: os eixos dela e as partes do apoio como ela as vê
    for (a, b, *_r), direcao in zip(linhas, lados):
        ao_longo = np.subtract(b, a) / math.dist(a, b)
        fora = np.cross(direcao, ao_longo)
        # o plano que corre ao longo do apoio pode passar só pela alma: ali quem conta é a caixa do perfil
        corre = [not chapa and abs(fora @ q.R[:, 0]) < 0.2 for q in prismas]
        inteiras = [q if chapa else _ate_o_plano(q, a, fora, d) for q, c, d in zip(prismas, corre, dobras) if not c]
        # a barra acaba no esquadro; a viga do pavimento, a prumo, também na dobra: ao longo dela conta a distância em planta (MET.32f)
        corre_em = ao_longo * (1.0, 1.0, 0.0) / float(ao_longo[:2] @ ao_longo[:2]) if isinstance(x, Viga) else ao_longo
        trechos.append((fora, np.column_stack([corre_em, fora, direcao]), (*inteiras, *_envolventes([q for q, c in zip(prismas, corre) if c]))))

    def cortes(t: float) -> list[tuple]:
        """[(de, até, peça, trecho)]: onde cada parte do apoio está no caminho, com a peça a `t` da linha."""
        saida = []
        for n, (_fora, eixos, partes) in enumerate(trechos):
            if (pontas := _aparada(linhas, lados, n, t) if len(linhas) > 1 else linhas[n][:2]) is None:
                continue
            comprimento = math.dist(*pontas)
            for q in partes:
                faces = [(f - np.array(pontas[0], float)) @ eixos for f in q.faces]
                z = _no_plano_a_prumo((0.0, 0.0, 0.0), (comprimento, 0.0, 0.0), faces)
                if meia:
                    z = z + _na_faixa(faces, comprimento, meia - 1e-6)
                if z:
                    saida.append((min(z), max(z), q, n))
        return saida

    def atravessa(q, n: int) -> bool:
        return not chapa and abs(lados[n] @ q.R[:, 0]) > 0.4 and abs(trechos[n][0] @ q.R[:, 0]) < 0.2
    if not (achados := cortes(0.0)):
        return _ate_a_face(edificio, x, linhas, giro, prismas, eixo, sinal)
    baixo, t, perto, trecho = min(achados, key=lambda c: (round(max(0.0, c[0], -c[1]), 9), atravessa(*c[2:])))
    _conferir_apoio(edificio, x, perto, lados[trecho], max(0.0, baixo, -t))
    recusa = f"{x.nome}: a peça de apoio corre na direção escolhida; use outro lado"
    if atravessa(perto, trecho):
        raise cm.ComandoRecusado(recusa)
    def no_caminho(t: float) -> list[tuple]:
        return [c for c in cortes(t) if c[1] > t + 1e-7 and c[0] < t + ocupa - 1e-7]
    # a parte que ainda fica no caminho empurra a peça; a que está além dela, não
    while achados := no_caminho(t):
        _de, ate, q, n = min(achados, key=lambda c: c[:2])
        # a parte que sai do apoio para o lado escolhido (o apoio em L) só se vence andando o comprimento dela
        if atravessa(q, n) and (ate > t + ocupa or n != trecho and linhas[n][3] == linhas[trecho][3]):
            raise cm.ComandoRecusado(recusa)
        t = ate
    if len(linhas) > 1:                      # o trecho que encurta na dobra ao andar pode ter deixado o canto que o empurrou: volta até tocar
        preso = max((c[1] for c in cortes(t) if t - ocupa < c[1] <= t), default=t)
        if t - preso > 1e-7 and not no_caminho(preso):
            return preso
        while t - preso > 1e-7:
            meio = (preso + t) / 2
            preso, t = (meio, t) if no_caminho(meio) else (preso, meio)
    return t


def encostar(edificio, ids, apoio_id: str, lado: str = EM_CIMA, folga: float = 0.0):
    """Comando: a face das barras e vigas de `ids` encosta na face da peça de apoio, com a `folga` (m); o deslocamento sai da medida entre as duas
    no ponto em que se encontram. A linha não muda."""
    from estructo.geometria import pecas_de_aco as pa
    from estructo.modelo import comandos as cm
    if lado not in LADOS:
        raise cm.ComandoRecusado(f"lado desconhecido: {lado}")
    escolha = [(t, x) for t, x in pecas(edificio, ids) if t != "Pilar" and x.id != apoio_id]
    if not escolha:
        raise cm.ComandoRecusado("selecione as barras ou vigas de aço que vão encostar; o pilar do pavimento não encosta por aqui")
    if presa := next((x.nome for t, x in escolha if not campos_de(edificio, t, x)), None):
        raise cm.ComandoRecusado(f"{presa}: a macro define a posição; solte as barras dela antes")
    prismas = pa.prismas(edificio, {apoio_id}, inteiras=True, quebradas=True)
    if not prismas:
        raise cm.ComandoRecusado("escolha uma peça de aço como apoio")
    posicao, desloca, valor, sinal = LADOS[lado]
    alterados = []
    for tipo, x in escolha:
        a_prumo = 1.0
        if tipo == "BarraMetalica":
            eixo, quartos = 0 if posicao == "pos_plano" else 1, bm.quadro_da_posicao(x.inicio, x.fim, x.angulo)[2]
            if x.flecha:                                                     # no arco, a medida é no raio do encontro (AS.4c)
                linha = bm.linha(x)
                t = _ate_a_face(edificio, x, [(a, b, 0.0, 0) for a, b in zip(linha, linha[1:])], x.angulo, prismas, eixo, sinal)
            else:
                meias = [max(m) for m in zip(*(bm.meias_medidas(x.perfil, quartos, k) for k in (0.0, 1.0)))]
                t = _ate_o_conjunto(edificio, x, [(x.inicio, x.fim, 0.0, 0)], x.angulo, prismas, eixo, sinal, max(0.0, folga) + 2 * meias[eixo],
                                     0.0 if eixo else meias[1])
        elif posicao == "pos_plano":
            t = _ate_o_conjunto(edificio, x, _linhas_da_viga(edificio, x, True), 0.0, prismas, 0, sinal, max(0.0, folga) + x.b, x.h / 2)
        else:
            t, a_prumo = _a_prumo(edificio, x, prismas, sinal)
        ate = sinal * (t + folga * a_prumo)
        if tipo == "Viga" and lado == EM_CIMA:
            ate += x.h * (a_prumo - 1.0)         # na inclinada, a altura medida a prumo é maior que a do perfil
        mudam = {posicao: valor, desloca: round(ate, 6) + 0.0}
        if tipo == "Viga":
            campos = ("alinhamento", "excentricidade") if posicao == "pos_plano" else ("dfs", "dfs_fim")
            mudam = {c: v for c, v in _na_viga(edificio, x, {**estado(tipo, x), **mudam}).items() if c in campos}
        mudam = {c: v for c, v in mudam.items() if getattr(x, c) != v}
        if mudam:
            alterados += cm.alterar(edificio, x.id, **mudam).alterados
    nome = escolha[0][1].nome if len(escolha) == 1 else f"{len(escolha)} peças"
    return cm.Diferenca(f"Encostar {nome}", edificio.id, alterados=tuple(alterados))


# --- a figura -----------------------------------------------------------------------------------------------------------
def secao_no_quadro(tipo: str, x, contorno) -> tuple[list[tuple[float, float]], tuple[float, float], tuple[float, float]]:
    """(o contorno do perfil visto de frente, a meia largura e a meia altura, o deslocamento do eixo), em m, com a linha lançada na origem, o
    lado direito em x e o de cima em y. `contorno`: do perfil, com o centro da caixa na origem."""
    agora = estado(tipo, x)
    if tipo == "BarraMetalica":
        pontas, giro, perfil = (x.inicio, x.fim), x.angulo, x.perfil
    elif tipo == "Viga":
        pontas, giro, perfil = ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0)), 0.0, x.perfil
    else:
        pontas, perfil = ((0.0, 0.0, 0.0), (0.0, 0.0, 1.0)), next((lc.perfil for lc in reversed(x.lances) if lc.perfil), "")
        largura = (math.cos(x.angulo), math.sin(x.angulo), 0.0)                                     # a do pilar, na planta
        _x, l0, a0 = bm.eixos_locais(*pontas, 0.0)
        giro = math.atan2(_produto(largura, a0), _produto(largura, l0))
    _x, largura, altura = bm.eixos_locais(*pontas, giro)
    direita, cima, quartos = bm.quadro_da_posicao(*pontas, giro)
    meias = bm.meias_medidas(perfil, quartos)
    centro = (agora["desloc_lateral"] + _SINAL[agora["pos_plano"]] * meias[0], agora["desloc_altura"] + _SINAL[agora["pos_altura"]] * meias[1])
    no_espaco = ([u * p + v * q for p, q in zip(largura, altura)] for u, v in contorno)
    return [(_produto(q, direita) + centro[0], _produto(q, cima) + centro[1]) for q in no_espaco], meias, centro
