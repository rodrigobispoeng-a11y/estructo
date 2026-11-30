"""Editor estilo CAD da elevação dos cabos (pedido do Rodrigo em 02/11/2026): a cena que o
componente JavaScript desenha, os objetos que ele deixa editar e as ações que ele devolve.

Sem Streamlit. O desenho é o próprio DXF gerado por ``protensao_dxf.desenhar`` (o que se vê no
editor é o que sai no arquivo), decomposto em linhas, preenchimentos e textos nas coordenadas da
viga (cm, x da face inicial, y do fundo). As ações mexem no dicionário de ajustes da página.
"""

from __future__ import annotations

import copy
import io
import math
import string

import ezdxf
from ezdxf import colors, disassemble
from ezdxf import path as ezpath

from . import protensao_detalhe as pd
from . import protensao_dxf as pdxf

# encontro mais perto da face que o detalhamento aceita: tubo + 50 cm retos + 20 cm de curva
# (88,4 cm), arredondado para cima
ENCONTRO_MIN = math.ceil(pd.TUBO + pd.RETO + 20)
DIST_CURVA = 0.25                     # cm: tolerância para achatar arcos e círculos
ALINH_H = {0: "start", 1: "middle", 2: "end", 3: "start", 4: "middle", 5: "start"}
ALINH_V = {0: "alphabetic", 1: "text-after-edge", 2: "central", 3: "hanging"}


def _r(v: float) -> float:
    return round(float(v), 2)


def _cor(doc, e) -> str | None:
    """Cor do traço: RGB verdadeiro, ACI da entidade ou da camada; None = cor da tinta (ACI 7)."""
    if e.dxf.hasattr("true_color"):
        return colors.int2rgb(e.dxf.true_color).to_hex()
    aci = e.dxf.get("color", 256)
    if aci in (0, 256):
        try:
            aci = doc.layers.get(e.dxf.layer).color
        except ezdxf.DXFTableEntryNotFoundError:
            aci = 7
    aci = abs(aci)
    if aci == 7 or not 1 <= aci <= 255:
        return None
    return colors.aci2rgb(aci).to_hex()


TRACOS = {"DASHED": "t", "HIDDEN": "t", "DASHDOT": "tp", "CENTER": "tp"}


def _tipo_linha(doc, e) -> str:
    """"t" tracejado, "tp" traço-ponto, "" contínuo (da entidade ou da camada)."""
    lt = e.dxf.get("linetype", "BYLAYER").upper()
    if lt in ("BYLAYER", "BYBLOCK"):
        try:
            lt = doc.layers.get(e.dxf.get("layer", "0")).dxf.get("linetype", "CONTINUOUS").upper()
        except ezdxf.DXFTableEntryNotFoundError:
            lt = "CONTINUOUS"
    return TRACOS.get(lt, "")


def _pontos(p) -> list[list[float]]:
    return [[_r(v.x), _r(v.y)] for v in p.flattening(DIST_CURVA)]


def cena(dados_dxf) -> dict:
    """Primitivas do DXF para o editor: ``tracos`` (polilinhas), ``areas`` (preenchimentos),
    ``textos`` e a ``caixa`` [xmin, ymin, xmax, ymax], com os blocos explodidos. Aceita os bytes
    do DXF ou o próprio documento ezdxf (sem ler de novo)."""
    doc = dados_dxf if not isinstance(dados_dxf, (bytes, bytearray)) else \
        ezdxf.read(io.StringIO(dados_dxf.decode("utf-8")))
    tracos, areas, textos = [], [], []
    xs, ys = [], []
    for e in disassemble.recursive_decompose(doc.modelspace()):
        camada = e.dxf.get("layer", "0")
        cor = _cor(doc, e)
        t = e.dxftype()
        if t == "TEXT":
            al_h, al_v = e.dxf.get("halign", 0), e.dxf.get("valign", 0)
            p = e.dxf.align_point if (al_h or al_v) and e.dxf.hasattr("align_point") \
                else e.dxf.insert
            item = {"t": e.plain_text(), "x": _r(p.x), "y": _r(p.y), "a": _r(e.dxf.height),
                    "r": _r(e.dxf.get("rotation", 0)), "h": ALINH_H.get(al_h, "start"),
                    "v": ALINH_V.get(al_v, "alphabetic"), "c": cor, "l": camada}
            if e.dxf.handle and camada.startswith("PROT-"):      # texto nosso, editável na tela
                item["k"] = pdxf.chave_texto(e)
            textos.append(item)
            xs.append(p.x)
            ys.append(p.y)
            continue
        if t == "MTEXT":
            p = e.dxf.insert
            for i, linha in enumerate(e.plain_text().split("\n")):
                a = e.dxf.get("char_height", 2.5)
                textos.append({"t": linha, "x": _r(p.x), "y": _r(p.y - i * 1.6 * a), "a": _r(a),
                               "r": _r(e.dxf.get("rotation", 0)), "h": "start",
                               "v": "hanging", "c": cor, "l": camada})
            continue
        if t == "HATCH":
            rgb = e.rgb
            preench = colors.RGB(*rgb).to_hex() if rgb else cor
            for p in ezpath.from_hatch(e):
                pts = _pontos(p)
                if len(pts) > 2:
                    areas.append({"p": pts, "c": preench, "l": camada})
            continue
        for prim in disassemble.to_primitives([e]):
            if prim.path is None:
                continue
            pts = _pontos(prim.path)
            if len(pts) < 2:
                continue
            cheio = t in ("SOLID", "TRACE")
            if cheio:
                areas.append({"p": pts, "c": cor, "l": camada})
            else:
                tracos.append({"p": pts, "c": cor, "l": camada, "d": _tipo_linha(doc, e)})
            xs += [q[0] for q in pts]
            ys += [q[1] for q in pts]
    caixa = [min(xs), min(ys), max(xs), max(ys)] if xs else [0, 0, 100, 100]
    return {"tracos": tracos, "areas": areas, "textos": textos, "caixa": [_r(v) for v in caixa]}


def objetos(det: pd.DetalheCabos, aj: pd.Ajustes) -> dict:
    """O que o editor deixa pegar com o mouse: eixos, seções, cotas manuais e ancoragens, e os
    pontos de encaixe (cantos da viga e vértices das camadas)."""
    extras = [round(x, 1) for x in aj.eixos_extras]
    eixos = [{"id": f"eixo:{x:g}", "x": x, "o": o,
              "extra": any(abs(x - e) < 0.5 for e in extras)}
             for x, o in pd.eixos_finais(det, aj)]
    secoes = [{"id": f"secao:{n}", "nome": n, "x": x} for n, x in aj.secoes]
    k = aj.escala / 50
    cotas = []
    for i, c in enumerate(aj.cotas):
        # linha de cota desenhada: afastada pela normal à esquerda de 1 -> 2 (cota_alinhada)
        comp = max(c.medida, 1e-9)
        nx, ny = -(c.y2 - c.y1) / comp, (c.x2 - c.x1) / comp
        a = c.afastamento * k
        cotas.append({"id": f"cota:{i}", "x1": c.x1, "y1": c.y1, "x2": c.x2, "y2": c.y2,
                      "lx1": c.x1 + nx * a, "ly1": c.y1 + ny * a,
                      "lx2": c.x2 + nx * a, "ly2": c.y2 + ny * a})
    anc = []
    for ponta, arr, x in (("ini", det.arranjo_inicio, 0.0), ("fim", det.arranjo_fim,
                                                           det.comprimento)):
        for i, (o, tipo) in enumerate(zip(arr.camadas, pd.tipos_ancoragem(det, aj, ponta))):
            anc.append({"id": f"anc:{ponta}:{i}", "ponta": ponta, "camada": i, "x": x, "y": o,
                        "tipo": tipo, "lim": list(pd.limites_camada(arr, det.h, i))})
    L, h = det.comprimento, det.h
    # curvas de transição com o ponto de controle (spline fixada, pontas com inclinação fixa)
    curvas = []
    for ponta, xr, xe in (("ini", pd.TUBO + pd.RETO, det.desvio_inicio),
                          ("fim", L - pd.TUBO - pd.RETO, L - det.desvio_fim)):
        ye, me = pd._ordenada(det.medio, xe), pd._inclinacao(det.medio, xe)
        for i, c in enumerate(det.camadas):
            o = c.ordenada_inicio if ponta == "ini" else c.ordenada_fim
            manual = det.controles.get(f"{ponta}:{i}")
            cx, cy = pd.ponto_de_controle(det.medio, xr, o, xe, manual)
            curvas.append({"id": f"{ponta}:{i}", "x0": xr, "y0": o, "x2": xe, "y2": ye, "s2": me,
                           "cx": cx, "cy": cy, "manual": manual is not None})
    # placas na vista frontal (corte das ancoragens), para selecionar e mover na seção também:
    # um corte só quando as duas faces são iguais (a placa dali vale para as duas pontas)
    placas = []
    k = aj.escala / 50
    x0 = L + 230 * k
    passo = det.bw * pdxf.CORTE + 220 * k
    ai, af = det.arranjo_inicio, det.arranjo_fim
    vistas = [(("ini", "fim"), ai)] if ai.placas == af.placas else [(("ini",), ai), (("fim",), af)]
    for j, (pontas, arr) in enumerate(vistas):
        xv = x0 + j * passo
        for z, o in arr.placas:
            i = min(range(len(arr.camadas)), key=lambda c: abs(arr.camadas[c] - o))
            j = arr.colunas.index(round(z, 2))
            placas.append({"id": f"placa:{'+'.join(pontas)}:{i}:{z:g}", "pontas": list(pontas),
                           "camada": i, "coluna": j, "z": z,
                           "x": _r(xv + z * pdxf.CORTE), "y": _r(o * pdxf.CORTE),
                           "o": o, "escala": pdxf.CORTE})
    encaixes = {(0.0, 0.0), (L, 0.0), (0.0, h), (L, h)}
    for c in det.camadas:
        encaixes |= {(_r(x), _r(y)) for x, y in c.pontos}
    for x, o in pd.eixos_finais(det, aj):
        encaixes |= {(_r(x), 0.0), (_r(x), _r(h)), (_r(x), _r(o))}
    # nós: encontro do cabo médio com cada eixo, para mover a elevação (Rodrigo, 05/11/2026)
    lo, hi = pd.limites_no(h)
    editados = {round(float(x), 1) for x in (getattr(aj, "nos", None) or {})}
    nos = [{"id": f"no:{x:g}", "x": x, "y": o, "lim": [lo, hi],
            "editado": round(x, 1) in editados} for x, o in pd.eixos_finais(det, aj)]
    # balões dos eixos: arrastáveis na horizontal, todos na mesma altura
    kb = aj.escala / 50
    baloes = [{"id": f"balao:{x:g}", "xe": x, "x": xc, "y": h + 105 * kb,
               "r": pdxf.R_EIXO * kb, "manual": any(abs(float(xm) - x) < 0.5
                                                     for xm in (aj.baloes or {}))}
              for (x, _), xc in zip(pd.eixos_finais(det, aj), pdxf.centros_baloes(det, aj))]
    return {"L": L, "h": h, "escala": aj.escala, "eixos": eixos, "nos": nos, "baloes": baloes,
            "secoes": secoes,
            "cotas": cotas,
            "ancoragens": anc, "placas": placas, "curvas": curvas, "encaixes": sorted(encaixes),
            "desvio": [det.desvio_inicio, det.desvio_fim]}


def ajustes_padrao() -> dict:
    """Ajustes de uma viga como a página guarda (listas simples, prontas para o estado)."""
    return {"titulo": "", "quantidade": 1, "escala": 50, "desvio_ini": pd.DESVIO,
            "desvio_fim": pd.DESVIO, "orient_ini": "Automática", "orient_fim": "Automática",
            "eixos_extras": [], "eixos_ocultos": [], "secoes": [], "anc_ini": [], "anc_fim": [],
            "cotas": [], "passiva": True, "cam_ini": [], "cam_fim": [], "curvas": {}, "textos": {},
            "nos": {}, "col_ini": [], "col_fim": [], "baloes": {},
            "ativas": None, "passivas": None}     # D76: None = da tabela do TQS ou suposta


def para_ajustes(a: dict) -> pd.Ajustes:
    """Dicionário da página -> ``Ajustes`` do desenho."""
    return pd.Ajustes(
        titulo=a["titulo"], quantidade=int(a["quantidade"]), escala=int(a["escala"]),
        eixos_extras=[float(x) for x in a["eixos_extras"]],
        eixos_ocultos=[float(x) for x in a["eixos_ocultos"]],
        secoes=[(str(n), float(x)) for n, x in a["secoes"]],
        ancoragens_inicio=list(a["anc_ini"]), ancoragens_fim=list(a["anc_fim"]),
        cotas=[pd.Cota(*map(float, c[:4]), texto=str(c[4] or ""), afastamento=float(c[5]))
               for c in a["cotas"]],
        textos={str(k): str(v) for k, v in (a.get("textos") or {}).items()},
        nos={float(k): float(v) for k, v in (a.get("nos") or {}).items()},
        baloes={float(k): float(v) for k, v in (a.get("baloes") or {}).items()})


def _proxima_secao(secoes) -> str:
    usados = {str(n) for n, _ in secoes}
    for letra in string.ascii_uppercase[1:]:          # A fica para o corte do TQS
        if letra not in usados:
            return letra
    return f"S{len(secoes) + 1}"


def _mover_camadas(a: dict, acao: dict, det: pd.DetalheCabos) -> dict:
    """Camadas de placas selecionadas juntas (no gabarito ou na vista frontal) sobem ou descem
    ``dy`` (Rodrigo, 03/11/2026). Se o deslocamento todo passa da borda ou do espaçamento mínimo,
    anda o máximo que cabe, de 0,5 em 0,5 cm."""
    dy_pedido = float(acao.get("dy", 0))
    for g in acao.get("grupos") or []:
        ponta = g["ponta"]
        arr = det.arranjo_inicio if ponta == "ini" else det.arranjo_fim
        campo = "cam_ini" if ponta == "ini" else "cam_fim"
        n = len(arr.camadas)
        sel = {int(i) for i in g.get("camadas", []) if 0 <= int(i) < n}
        if not sel:
            continue
        atual = (list(a.get(campo) or []) + [None] * n)[:n]
        passos = int(abs(dy_pedido) / 0.5 + 1e-9)
        candidatos = [dy_pedido] + [math.copysign(0.5 * m, dy_pedido)
                                    for m in range(passos, 0, -1)]
        for dy in candidatos:
            novas = [round(arr.camadas[i] + dy, 2) if i in sel else atual[i] for i in range(n)]
            try:
                pd.mover_camadas(arr, det.h, novas)
            except ValueError:
                continue
            a[campo] = novas
            break
    return a


def _mover_colunas(a: dict, acao: dict, det: pd.DetalheCabos) -> dict:
    """Colunas de placas selecionadas na vista frontal andam ``dx`` na largura (Rodrigo,
    05/11/2026). Se o deslocamento todo passa da folga até a face lateral ou do espaçamento
    mínimo entre placas da mesma camada, anda o máximo que cabe, de 0,5 em 0,5 cm."""
    dx_pedido = float(acao.get("dx", 0))
    for g in acao.get("grupos") or []:
        ponta = g["ponta"]
        arr = det.arranjo_inicio if ponta == "ini" else det.arranjo_fim
        campo = "col_ini" if ponta == "ini" else "col_fim"
        n = len(arr.colunas)
        sel = {int(i) for i in g.get("colunas", []) if 0 <= int(i) < n}
        if not sel:
            continue
        atual = (list(a.get(campo) or []) + [None] * n)[:n]
        passos = int(abs(dx_pedido) / 0.5 + 1e-9)
        candidatos = [dx_pedido] + [math.copysign(0.5 * m, dx_pedido)
                                    for m in range(passos, 0, -1)]
        for dx in candidatos:
            novas = [round(arr.colunas[i] + dx, 2) if i in sel else atual[i] for i in range(n)]
            try:
                pd.mover_colunas(arr, det.bw, novas)
            except ValueError:
                continue
            a[campo] = novas
            break
    return a


def aplicar(a: dict, acao: dict, det: pd.DetalheCabos, aj: pd.Ajustes) -> dict:
    """Aplica uma ação do editor ao dicionário de ajustes da viga (cópia nova).

    Ações (``tipo``): eixo {x}, secao {x}, cota {x1, y1, x2, y2, afastamento}, ancoragem
    {ponta, camada} (ativa -> passiva -> sem -> ativa), encontro {x} (ponta mais perto),
    camada {ponta, camada, y | reset} (posição da ancoragem na face, presa à faixa permitida),
    curva {id, x, y | reset} (ponto de controle da transição), apagar {id}, passiva {valor},
    mover {id, x | dx, dy} (eixo e seção para o x novo; cota deslocada; Rodrigo, 03/11/2026) e
    texto {chave, texto | reset} (texto do desenho editado na tela)."""
    a = copy.deepcopy(a)
    tipo = acao.get("tipo")
    if tipo == "lote":                                # várias ações de uma vez (seleção múltipla)
        for sub in acao.get("acoes") or []:
            a = aplicar(a, sub, det, para_ajustes(a))
        return a
    if tipo == "camadas":                             # várias camadas de placas movidas juntas
        return _mover_camadas(a, acao, det)
    if tipo == "colunas":                             # colunas de placas (vista frontal)
        return _mover_colunas(a, acao, det)
    L = det.comprimento
    if tipo == "eixo":
        x = round(min(max(float(acao["x"]), 0.0), L), 1)
        ocultos = [o for o in a["eixos_ocultos"] if abs(o - x) < 0.5]
        if ocultos:                                   # clicou em cima de um eixo escondido
            a["eixos_ocultos"] = [o for o in a["eixos_ocultos"] if o not in ocultos]
        elif not any(abs(xe - x) < 0.5 for xe, _ in pd.eixos_finais(det, aj)):
            a["eixos_extras"] = sorted(a["eixos_extras"] + [x])
    elif tipo == "secao":
        x = round(min(max(float(acao["x"]), 0.0), L), 1)
        a["secoes"] = a["secoes"] + [[_proxima_secao(a["secoes"]), x]]
    elif tipo == "cota":
        c = [round(float(acao[k]), 1) for k in ("x1", "y1", "x2", "y2")]
        if math.hypot(c[2] - c[0], c[3] - c[1]) >= 0.5:
            a["cotas"] = a["cotas"] + [c + ["", round(float(acao.get("afastamento", 15)), 1)]]
    elif tipo == "ancoragem":
        ponta, i = acao["ponta"], int(acao["camada"])
        campo = "anc_ini" if ponta == "ini" else "anc_fim"
        tipos = pd.tipos_ancoragem(det, aj, ponta)
        if 0 <= i < len(tipos):
            tipos[i] = {"A": "P", "P": "", "": "A"}[tipos[i]]
            a[campo] = tipos
    elif tipo == "encontro":
        x = float(acao["x"])
        minimo = ENCONTRO_MIN
        if x <= L / 2:
            a["desvio_ini"] = round(min(max(x, minimo), L / 2), 0)
        else:
            a["desvio_fim"] = round(min(max(L - x, minimo), L / 2), 0)
    elif tipo == "apagar":
        alvo = str(acao["id"])
        grupo, _, chave = alvo.partition(":")
        if grupo == "eixo":
            x = float(chave)
            if any(abs(x - e) < 0.5 for e in a["eixos_extras"]):
                a["eixos_extras"] = [e for e in a["eixos_extras"] if abs(x - e) >= 0.5]
            else:
                a["eixos_ocultos"] = a["eixos_ocultos"] + [x]
        elif grupo == "secao":
            a["secoes"] = [s for s in a["secoes"] if str(s[0]) != chave]
        elif grupo == "cota":
            i = int(chave)
            a["cotas"] = [c for j, c in enumerate(a["cotas"]) if j != i]
        elif grupo == "balao":                        # o balão volta à posição automática
            x = float(chave)
            a["baloes"] = {k: v for k, v in (a.get("baloes") or {}).items()
                           if abs(float(k) - x) >= 0.5}
        elif grupo == "no":                           # o nó volta à ordenada original
            x = float(chave)
            a["nos"] = {k: v for k, v in (a.get("nos") or {}).items()
                        if abs(float(k) - x) >= 0.5}
    elif tipo == "camada":                            # posição da camada de placas na face
        ponta, i = acao["ponta"], int(acao["camada"])
        arr = det.arranjo_inicio if ponta == "ini" else det.arranjo_fim
        campo = "cam_ini" if ponta == "ini" else "cam_fim"
        n = len(arr.camadas)
        atual = list(a.get(campo) or [])
        atual = (atual + [None] * n)[:n]
        if 0 <= i < n:
            if acao.get("reset"):
                atual[i] = None
            else:
                lo, hi = pd.limites_camada(arr, det.h, i)
                atual[i] = round(min(max(float(acao["y"]), lo), hi), 2)
            a[campo] = atual if any(o is not None for o in atual) else []
    elif tipo == "curva":                             # ponto de controle da transição
        curvas = dict(a.get("curvas") or {})
        cid = str(acao["id"])
        if acao.get("reset"):
            curvas.pop(cid, None)
        else:
            curvas[cid] = [round(float(acao["x"]), 1), round(float(acao["y"]), 2)]
        a["curvas"] = curvas
    elif tipo == "passiva":
        a["passiva"] = bool(acao.get("valor"))
    elif tipo == "mover":
        grupo, _, chave = str(acao["id"]).partition(":")
        if grupo == "eixo":
            antigo = float(chave)
            x = round(min(max(float(acao["x"]), 0.0), L), 1)
            outros = [xe for xe, _ in pd.eixos_finais(det, aj) if abs(xe - antigo) >= 0.5]
            if abs(x - antigo) >= 0.1 and not any(abs(xe - x) < 0.5 for xe in outros):
                if any(abs(antigo - e) < 0.5 for e in a["eixos_extras"]):
                    a["eixos_extras"] = [e for e in a["eixos_extras"] if abs(antigo - e) >= 0.5]
                else:                                 # automático: fica oculto, entra um extra
                    a["eixos_ocultos"] = a["eixos_ocultos"] + [antigo]
                a["eixos_extras"] = sorted(a["eixos_extras"] + [x])
        elif grupo == "secao":
            x = round(min(max(float(acao["x"]), 0.0), L), 1)
            a["secoes"] = [[n, x] if str(n) == chave else [n, xs] for n, xs in a["secoes"]]
        elif grupo == "balao":                        # balão do eixo, só na horizontal
            x = float(chave)
            idx = next((i for i, (xe, _) in enumerate(pd.eixos_finais(det, aj))
                        if abs(xe - x) < 0.5), None)
            if idx is not None:
                xc = pdxf.centros_baloes(det, aj)[idx]
                novo = xc + float(acao.get("dx", 0))
                bal = {k: v for k, v in (a.get("baloes") or {}).items()
                       if abs(float(k) - x) >= 0.5}
                bal[f"{x:g}"] = round(novo - x, 1)
                a["baloes"] = bal
        elif grupo == "no":                           # elevação do cabo no eixo, na vertical
            x = float(chave)
            o = next((oo for xe, oo in pd.eixos_finais(det, aj) if abs(xe - x) < 0.5), None)
            if o is not None:
                lo, hi = pd.limites_no(det.h)
                y = acao.get("y")
                y = (o + float(acao.get("dy", 0))) if y is None else float(y)
                nos = {k: v for k, v in (a.get("nos") or {}).items() if abs(float(k) - x) >= 0.5}
                nos[f"{x:g}"] = round(min(max(y, lo), hi), 1)
                a["nos"] = nos
        elif grupo == "cota":
            i, dx, dy = int(chave), float(acao.get("dx", 0)), float(acao.get("dy", 0))
            a["cotas"] = [[round(c[0] + dx, 1), round(c[1] + dy, 1), round(c[2] + dx, 1),
                           round(c[3] + dy, 1), *c[4:]] if j == i else c
                          for j, c in enumerate(a["cotas"])]
    elif tipo == "texto":
        textos = dict(a.get("textos") or {})
        chave = str(acao["chave"])
        if acao.get("reset") or acao.get("texto") is None:
            textos.pop(chave, None)
        else:
            textos[chave] = str(acao["texto"])
        a["textos"] = textos
    return a
