"""O que o Tekla devolveria na leitura das peças de um envio (TK.2), sem o Tekla: pelas convenções medidas no Tekla Structures 2025
(`docs/inventario/TEKLA-PONTE.md`). Serve à comparação do edifício aberto com o modelo e aos testes. Sem Qt.

O envio precisa ser o de `edificio_para_tekla` sem catálogo: as medidas saem dos nomes paramétricos dos perfis."""
from __future__ import annotations

import math
import re

from estructo.tekla.curvas import PONTO_DE_ARCO
from estructo.tekla.marca import _normal

CODIGO = {"HI": "I", "W": "I", "CC": "C", "U": "U", "L": "L", "P": "M", "PD": "RO", "T": "T", "D": "RU", "PL": "B", "": "B"}


TIPOS_DE_SOLDA = {"Filete": "WELD_TYPE_FILLET", "Penetração total": "WELD_TYPE_BEVEL_GROOVE_SINGLE_BEVEL_BUTT",
                  "Penetração parcial": "WELD_TYPE_SINGLE_BEVEL_BUTT_WITH_BROAD_ROOT_FACE"}


def _secao(perfil):
    prefixo = re.match(r"[A-Z]*", perfil).group(0)
    n = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", perfil)]
    codigo = CODIGO[prefixo]
    h, b = {"HI": lambda: (n[0], max(n[3::2])), "T": lambda: (n[0], n[3]), "CC": lambda: (n[0], n[3]), "PD": lambda: (n[0], n[0]), "D": lambda: (n[0], n[0])}.get(
        prefixo, lambda: (n[0], n[1] if len(n) > 1 else 0.0))()
    return codigo, h, b


def _canto(raio: float) -> dict:
    return {"chanfro": "CHAMFER_ROUNDING", "x": raio, "y": 0.0} if raio else {"chanfro": "CHAMFER_NONE"}


def _peca(d):
    codigo, h, b = _secao(d["perfil"])
    s = {"guid": d.get("id", ""), "classe": d["classe"] if d["classe"] in ("ContourPlate", "PolyBeam") else "Beam", "nome": d.get("nome", ""),
         "perfil": d["perfil"], "material": d["material"], "tipo_perfil": codigo, "height": h, "width": b,
         "tipo_material": "CONCRETE" if re.match(r"C\d|FCK", d["material"]) else "STEEL",
         "volume": d.get("volume", 0.0), "id": d.get("id", ""), "tipo": d.get("tipo", ""), "pavimento": d.get("pavimento", ""), "base": d.get("base")}
    if d["classe"] == "ContourPlate":
        c = d["contorno"]
        n = _normal(c)
        e = [abs(q) * h / 2 for q in n]
        if codigo == "B" and s["tipo_material"] == "STEEL":              # na chapa de aço, a altura é o menor lado e a largura, a espessura
            lados = [math.dist(q, r) for q, r in zip(c, (*c[1:], c[0]))]
            s.update(height=min(lados), width=h)
        s.update(contorno=[{"p": [*q[:2], q[2] + d.get("meia_altura", 0.0)], **_canto(r)} for q, r in zip(c, d.get("raios") or [0.0] * len(c))],
                 linha=c, eixo_x=[1, 0, 0], eixo_y=[0, 1, 0], minimo=[min(q[k] for q in c) - e[k] for k in range(3)], maximo=[max(q[k] for q in c) + e[k] for k in range(3)])
    elif d.get("arco"):                                                    # AS.4m
        c = d["contorno"]
        s.update(contorno=[{"p": q, "chanfro": PONTO_DE_ARCO if k == 1 else "CHAMFER_NONE"} for k, q in enumerate(c)], linha=c, arco=c, quarto=d["quarto"],
                 minimo=d["caixa"][0], maximo=d["caixa"][1], bruto=d["caixa"], centro=d["centro"], eixo_x=[1, 0, 0], eixo_y=[0, 1, 0])
    elif d["classe"] == "PolyBeam":                                        # o chumbador com gancho
        c = d["contorno"]
        s.update(contorno=[{"p": q, "chanfro": "CHAMFER_ROUNDING"} for q in c], linha=c, eixo_x=[1, 0, 0], eixo_y=[0, 1, 0],
                 minimo=[min(q[k] for q in c) - h / 2 for k in range(3)], maximo=[max(q[k] for q in c) + h / 2 for k in range(3)])
    else:
        a, f, meia_altura = d["inicio"], d["fim"], d.get("meia_altura", 0.0)
        c = sum((q - r) ** 2 for q, r in zip(a, f)) ** 0.5
        x = [(q - r) / c for q, r in zip(f, a)]
        y = d.get("altura") or ([-1, 0, 0] if abs(x[0]) < 0.9 else [0, 0, 1])
        m = sum(p * q for p, q in zip(x, y))
        y = [q - m * p for p, q in zip(x, y)]
        c = sum(q * q for q in y) ** 0.5
        y = [q / c for q in y]
        z = [x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]]
        meia = [abs(p) * h / 2 + abs(q) * b / 2 for p, q in zip(y, z)]
        s.update(linha=[a, f], inicio=[*a[:2], a[2] + meia_altura], fim=[*f[:2], f[2] + meia_altura], eixo_x=x, eixo_y=y, minimo=[min(p, q) - k for p, q, k in zip(a, f, meia)],
                 maximo=[max(p, q) + k for p, q, k in zip(a, f, meia)], tipo_viga="COLUMN" if d["classe"] == "Pilar" else "BEAM")
        for (_x, _y, z), n in d.get("planos", ()):                         # o pilar inclinado, cortado nos dois níveis
            if n[2] > 0.9999:
                s["maximo"][2] = min(s["maximo"][2], z)
            elif n[2] < -0.9999:
                s["minimo"][2] = max(s["minimo"][2], z)
    s["cortes"] = [_peca(c) for c in d.get("cortes", ())] + [{"classe": "CutPlane"} for _ in d.get("planos", ())]
    return s


def leitura(envio: dict, identificada: bool = True) -> dict:
    """O que `ponte_windows.ler` devolveria. `identificada=False`: como se o modelo tivesse nascido no Tekla."""
    m = envio["malha"]
    pecas = [_peca(p) for p in envio["pecas"]]

    def guid(q):
        return q if isinstance(q, str) else q.get("guid") or q["id"]
    parafusos = [{"guid": d["id"], **{k: d[k] for k in ("id", "nome", "diametro", "norma", "folga", "marca", "resumo", "pontos", "direcao")}, "obra": True,
                  "so_furo": False, "pecas": [guid(q) for q in d["pecas"]]} for d in envio.get("parafusos", ())]
    soldas = [{"guid": d["id"], **{k: d[k] for k in ("id", "nome", "marca", "resumo", "obra")}, "principal": guid(d["principal"]),
               "secundaria": guid(d["secundaria"]), "tipo": TIPOS_DE_SOLDA[d["tipo"]], "perna": d["perna"], "contorno": d["lados"] == "Todo o contorno",
               "perna_embaixo": d["perna"] if d["lados"] == "Dois lados" else 0.0, "eletrodo": d["eletrodo"]} for d in envio.get("soldas", ())]
    if not identificada:
        for p in pecas:
            p.update(id="", tipo="", pavimento="", base=None)
        for p in (*parafusos, *soldas):
            p.update(id="", nome="", marca="", resumo="")
    return {"formato": "estructo-tekla", "versao": 1, "tekla": {"modelo": "EST-TEKLA-01.db1"}, "pecas": pecas, "parafusos": parafusos, "soldas": soldas, "avisos": [], "perfis": [],
            "malhas": [{"id": "Estructo" if identificada else "", "envio": envio.get("envio", ""), "origem": [0, 0, 0], "eixo_x": [1, 0, 0], "eixo_y": [0, 1, 0],
                        **{k: m[k] for k in ("x", "y", "z", "rotulo_x", "rotulo_y", "rotulo_z")}}],
            "outros": {"Reinforcement": 0, "BoltGroup": 0, "BaseWeld": 0}}
