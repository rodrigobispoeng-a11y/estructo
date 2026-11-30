"""W.7 (fatia 1, 23/11/2026): ferramentas da aba «Protensão» do editor de armaduras. Sem Qt.

As ferramentas do editor de cabos do VigaCalc (`protensao_editor.aplicar`: eixo, seção, cota, ancoragem, encontro,
camadas de placas, curvas de transição, apagar, mover) sobre o documento da viga protendida (`protensao.desenho`):
os cliques chegam em m do documento e viram a ação do app em cm do detalhe dos cabos (x da face externa do primeiro
apoio, y do fundo), pela origem gravada em `aplicacao["protensao"]`.

O que muda o desenho vai para `Viga.protensao_ajustes` (só as chaves diferentes do padrão do app); o que muda o cabo
(«Elevação do cabo», «Trecho reto do cabo») vai para `Viga.cabo_edicoes` e vale no cálculo (`Tracado.edicoes`), de
modo que tensões, perdas, passiva e diagramas se refazem com o cabo editado. Tudo pelo comando `alterar` (desfazer).
"""
from __future__ import annotations

import copy
import math

from estructo.protensao import cabos
from estructo.protensao.vigacalc import protensao_editor as ped

CHAVE = "protensao"
TOLERANCIA = 15.0            # cm reais do detalhe: distância de pega de eixos, ancoragens, pontos de controle

# nome da ferramenta → número de cliques
FERRAMENTAS = {"Eixo": 1, "Seção": 1, "Cota": 2, "Ancoragem": 1, "Encontro": 1, "Mover eixo": 2,
               "Mover seção": 2, "Mover camada": 2, "Curva": 2, "Apagar": 1, "Elevação do cabo": 2,
               "Trecho reto do cabo": 3}
PEDIDOS = {"Eixo": ("Posição do eixo",), "Seção": ("Posição da seção",),
           "Cota": ("Primeiro ponto da cota", "Segundo ponto da cota"),
           "Ancoragem": ("Clique na ancoragem (ativa → passiva → sem)",),
           "Encontro": ("Ponto de encontro das camadas com o cabo médio",),
           "Mover eixo": ("Clique no eixo", "Nova posição"), "Mover seção": ("Clique na seção", "Nova posição"),
           "Mover camada": ("Clique na ancoragem da camada", "Nova altura na face"),
           "Curva": ("Clique no ponto de controle da curva", "Nova posição"),
           "Apagar": ("Clique no eixo, seção, cota, balão ou nó",),
           "Elevação do cabo": ("Ponto do cabo médio", "Nova altura"),
           "Trecho reto do cabo": ("Início do trecho", "Fim do trecho", "Altura do trecho")}


class ForaDoAlvo(ValueError):
    """O clique não pegou o que a ferramenta pede."""


# --------------------------------------------------------------------------------------------------- coordenadas
def info_do_documento(doc) -> dict | None:
    info = (getattr(doc, "aplicacao", None) or {}).get(CHAVE)
    return info if isinstance(info, dict) and "origem_cabos" in info else None


def para_cm(info: dict, ponto) -> tuple[float, float]:
    """m do documento → cm do detalhe dos cabos."""
    dx, dy = info["origem_cabos"]
    return (float(ponto[0]) - dx) * 100.0, (float(ponto[1]) - dy) * 100.0


def para_m(info: dict, x: float, y: float) -> tuple[float, float]:
    dx, dy = info["origem_cabos"]
    return dx + x / 100.0, dy + y / 100.0


def x_do_modelo(info: dict, x_cm: float) -> float:
    """x do detalhe (cm da face) → x do modelo de cálculo (m do eixo do primeiro apoio)."""
    return round((x_cm - float(info.get("ponta", 0.0))) / 100.0, 3)


# --------------------------------------------------------------------------------------------------- objetos
def objetos_do_detalhe(det, a: dict, cortes=None) -> dict:
    """Os objetos pegáveis do editor do app (`protensao_editor.objetos`), em listas simples (gravam no documento).
    `cortes`: os cortes reorganizados abaixo da elevação (`cabos.organizar_cortes`), que mudam a posição das placas."""
    o = ped.objetos(det, ped.para_ajustes(a))
    if cortes:
        o["placas"] = cabos.placas_nas_vistas(cortes, det)
    o["encaixes"] = [list(p) for p in o["encaixes"]]
    return o


def _perto(itens, x, y, chave_x="x", chave_y="y", tol=TOLERANCIA):
    melhor, dmin = None, tol
    for it in itens:
        d = math.hypot(float(it[chave_x]) - x, float(it[chave_y]) - y) if chave_y else abs(float(it[chave_x]) - x)
        if d <= dmin:
            melhor, dmin = it, d
    return melhor


def _eixo(obj, x, y):
    """Eixo pela distância em x, com o clique entre o fundo da viga e o balão."""
    if not (-TOLERANCIA <= y <= obj["h"] + 140.0 * obj["escala"] / 50.0):
        return None
    return _perto(obj["eixos"], x, y, chave_y=None)


def _dist_segmento(px, py, x1, y1, x2, y2) -> float:
    vx, vy = x2 - x1, y2 - y1
    t = max(0.0, min(1.0, ((px - x1) * vx + (py - y1) * vy) / max(vx * vx + vy * vy, 1e-12)))
    return math.hypot(px - x1 - t * vx, py - y1 - t * vy)


# --------------------------------------------------------------------------------------------------- ações
def acao(ferramenta: str, pontos_m, info: dict) -> dict:
    """A ação do editor de cabos (cm do detalhe) para os cliques `pontos_m` (m do documento). `ForaDoAlvo` quando o
    clique não pega o objeto pedido. «Elevação do cabo» e «Trecho reto do cabo» dão {"tipo": "cabo", "edicao": ...}
    em coordenadas do cálculo (x em m do eixo do primeiro apoio, y em cm do fundo)."""
    obj = info["objetos"]
    p = [para_cm(info, q) for q in pontos_m]
    x, y = p[0]
    L, h = obj["L"], obj["h"]
    if ferramenta in ("Eixo", "Seção", "Encontro"):
        if not -TOLERANCIA <= x <= L + TOLERANCIA:
            raise ForaDoAlvo("Clique ao longo da viga")
        return {"tipo": {"Eixo": "eixo", "Seção": "secao", "Encontro": "encontro"}[ferramenta], "x": round(x, 1)}
    if ferramenta == "Cota":
        (x2, y2) = p[1]
        return {"tipo": "cota", "x1": x, "y1": y, "x2": x2, "y2": y2, "afastamento": 15.0}
    if ferramenta in ("Ancoragem", "Mover camada"):
        anc = _perto(obj["ancoragens"], x, y)
        if anc is None:
            raise ForaDoAlvo("Clique numa ancoragem, na face da viga")
        if ferramenta == "Ancoragem":
            return {"tipo": "ancoragem", "ponta": anc["ponta"], "camada": anc["camada"]}
        return {"tipo": "camada", "ponta": anc["ponta"], "camada": anc["camada"], "y": round(p[1][1], 2)}
    if ferramenta == "Mover eixo":
        e = _eixo(obj, x, y)
        if e is None:
            raise ForaDoAlvo("Clique num eixo")
        return {"tipo": "mover", "id": e["id"], "x": round(p[1][0], 1)}
    if ferramenta == "Mover seção":
        s = _perto(obj["secoes"], x, y, chave_y=None)
        if s is None:
            raise ForaDoAlvo("Clique numa seção")
        return {"tipo": "mover", "id": s["id"], "x": round(p[1][0], 1)}
    if ferramenta == "Curva":
        c = _perto(obj["curvas"], x, y, "cx", "cy")
        if c is None:
            raise ForaDoAlvo("Clique no ponto de controle de uma curva de transição")
        return {"tipo": "curva", "id": c["id"], "x": p[1][0], "y": p[1][1]}
    if ferramenta == "Apagar":
        bal = _perto(obj["baloes"], x, y, tol=max(TOLERANCIA, max((b["r"] for b in obj["baloes"]), default=0)))
        if bal is not None and bal["manual"]:
            return {"tipo": "apagar", "id": bal["id"]}
        cota = next((c for c in obj["cotas"]
                     if _dist_segmento(x, y, c["lx1"], c["ly1"], c["lx2"], c["ly2"]) <= TOLERANCIA), None)
        if cota is not None:
            return {"tipo": "apagar", "id": cota["id"]}
        sec = _perto(obj["secoes"], x, y, chave_y=None)
        if sec is not None:
            return {"tipo": "apagar", "id": sec["id"]}
        e = _eixo(obj, x, y)
        if e is not None:
            return {"tipo": "apagar", "id": e["id"]}
        raise ForaDoAlvo("Clique num eixo, seção, cota ou balão")
    if ferramenta == "Elevação do cabo":
        if not 0.0 <= x <= L:
            raise ForaDoAlvo("Clique ao longo do cabo")
        return {"tipo": "cabo", "edicao": ["ponto", x_do_modelo(info, x), round(p[1][1], 1)]}
    if ferramenta == "Trecho reto do cabo":
        x1, x2 = sorted((x, p[1][0]))
        if x2 - x1 < 1.0 or x1 < 0.0 or x2 > L:
            raise ForaDoAlvo("Escolha um trecho ao longo do cabo")
        return {"tipo": "cabo", "edicao": ["trecho", x_do_modelo(info, x1), x_do_modelo(info, x2),
                                           round(p[2][1], 1)]}
    raise ValueError(f"ferramenta desconhecida: {ferramenta}")


def _so_mudancas(a: dict) -> dict:
    padrao = ped.ajustes_padrao()
    return {k: copy.deepcopy(v) for k, v in a.items() if k != "passiva" and padrao.get(k, object()) != v}


def campos_da_acao(viga, vp, acao_: dict) -> dict:
    """Os campos da viga para o comando `alterar` depois da ação: `cabo_edicoes` (cabo, restaurar_cabo) ou
    `protensao_ajustes` (o resto, pelo `protensao_editor.aplicar` do app sobre o detalhe atual)."""
    tipo = acao_.get("tipo")
    if tipo == "cabo":
        return {"cabo_edicoes": [*(copy.deepcopy(viga.cabo_edicoes) or []), list(acao_["edicao"])]}
    if tipo == "restaurar_cabo":
        return {"cabo_edicoes": []}
    if tipo == "restaurar_detalhe":
        return {"protensao_ajustes": {}}
    a = cabos.ajustes(viga)
    cabo, v = cabos.cabo_e_viga(vp.protensao, vp.entrada, vp.nome)
    det = cabos.detalhe(cabo, v, a)
    if tipo == "secoes_eixos":         # «Gerar seções nos eixos» (Eng. Rodrigo, 23/11/2026)
        return {"protensao_ajustes": _so_mudancas(cabos.gerar_secoes_nos_eixos(a, det))}
    novo = ped.aplicar(a, acao_, det, ped.para_ajustes(a))
    return {"protensao_ajustes": _so_mudancas(novo)}
