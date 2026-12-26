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


def _na_viga(x, novo: dict) -> dict:
    do_topo = {bm.ABAIXO: 0.0, bm.MEIO: x.h / 2, bm.ACIMA: x.h}[novo["pos_altura"]]
    dfs = round(-(novo["desloc_altura"] + do_topo), 9) + 0.0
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
            mudam = _na_viga(x, novo) if tipo == "Viga" else _no_pilar(x, novo)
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
    s = min(1.0, max(0.0, (uv * t - uw) / uu)) if det > 1e-9 * uu * vv else s
    return tuple(p + s * q for p, q in zip(a, u)), tuple(p + t * q for p, q in zip(c, v))


def _ate_a_face(barra, prismas, eixo: int, sinal: float) -> float:
    """m, na direção do quadro da barra, da linha até a face do apoio onde as duas se encontram."""
    import numpy as np

    from estructo.modelo import comandos as cm
    direcao = np.array(bm.quadro_da_posicao(barra.inicio, barra.fim, barra.angulo)[eixo]) * sinal
    achado, linha = None, bm.linha(barra)
    for prisma in prismas:
        ao_longo = prisma.R[:, 0]
        for a, b in zip(linha, linha[1:]):
            p, q = _mais_perto(a, b, prisma.origem + prisma.s0 * ao_longo, prisma.origem + prisma.s1 * ao_longo)
            if achado is None or math.dist(p, q) < achado[0]:
                achado = math.dist(p, q), p, prisma
    longe, p, prisma = achado
    if (arco := bm.arco(barra)) is not None:                 # AS.4c: o perfil se afasta no raio que passa pelo encontro
        s = arco.abscissa(p)
        p, direcao = arco.em(s), np.array(arco.girar(tuple(direcao.tolist()), arco.angulo(s)))
    raio = max(math.hypot(*c) for c in prisma.secao)
    normal = direcao - (direcao @ prisma.R[:, 0]) * prisma.R[:, 0]
    if longe > raio + ALCANCE:
        raise cm.ComandoRecusado(f"{barra.nome}: a peça de apoio não passa perto da barra")
    if np.linalg.norm(normal) < 0.2:
        raise cm.ComandoRecusado(f"{barra.nome}: a peça de apoio corre na direção escolhida; use outro lado")
    normal = normal / np.linalg.norm(normal)
    face = max(float(np.max(f @ normal)) for f in prisma.faces[:2])
    return (face - float(np.dot(p, normal))) / float(direcao @ normal)


def encostar(edificio, ids, apoio_id: str, lado: str = EM_CIMA, folga: float = 0.0):
    """Comando: a face das barras de `ids` encosta na face da peça de apoio, com a `folga` (m); o deslocamento sai da medida entre as duas no
    ponto em que se encontram. A linha não muda."""
    from estructo.geometria import pecas_de_aco as pa
    from estructo.modelo import comandos as cm
    if lado not in LADOS:
        raise cm.ComandoRecusado(f"lado desconhecido: {lado}")
    barras = [x for t, x in pecas(edificio, ids) if t == "BarraMetalica" and x.id != apoio_id]
    if not barras:
        raise cm.ComandoRecusado("selecione as barras que vão encostar; a viga e o pilar do pavimento não encostam por aqui")
    if presa := next((b.nome for b in barras if not campos_de(edificio, "BarraMetalica", b)), None):
        raise cm.ComandoRecusado(f"{presa}: a macro define a posição; solte as barras dela antes")
    prismas = pa.prismas(edificio, {apoio_id}, inteiras=True)
    if not prismas:
        raise cm.ComandoRecusado("escolha uma peça de aço como apoio")
    posicao, desloca, valor, sinal = LADOS[lado]
    alterados = []
    for b in barras:
        t = _ate_a_face(b, prismas, 0 if posicao == "pos_plano" else 1, sinal) + folga
        mudam = {c: v for c, v in ((posicao, valor), (desloca, round(sinal * t, 6) + 0.0)) if getattr(b, c) != v}
        if mudam:
            alterados += cm.alterar(edificio, b.id, **mudam).alterados
    nome = barras[0].nome if len(barras) == 1 else f"{len(barras)} barras"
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
