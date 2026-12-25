"""O que o Tekla devolveria na leitura das peças enviadas (TK.1), pelas convenções medidas no Tekla Structures 2025 (EST-TEKLA-01,
25/12/2026): eixo x ao longo da peça, eixo y na altura da seção, `pavimento`/`id`/`tipo` nas propriedades do usuário."""
import math
import re

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import barras_metalicas as bm
from estructo.modelo.elementos import LancePilar, Pilar, Viga

CODIGO = {"HI": "I", "W": "I", "CC": "C", "U": "U", "L": "L", "P": "M", "PD": "RO", "D": "RU", "": "B"}


def _secao(perfil):
    prefixo = re.match(r"[A-Z]*", perfil).group(0)
    n = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", perfil)]
    codigo = CODIGO[prefixo]
    h, b = {"HI": lambda: (n[0], n[3]), "CC": lambda: (n[0], n[3]), "PD": lambda: (n[0], n[0]), "D": lambda: (n[0], n[0])}.get(
        prefixo, lambda: (n[0], n[1] if len(n) > 1 else 0.0))()
    return codigo, h, b


def _peca(d):
    codigo, h, b = _secao(d["perfil"])
    s = {"guid": d.get("id", ""), "classe": "ContourPlate" if d["classe"] == "ContourPlate" else "Beam", "nome": d.get("nome", ""),
         "perfil": d["perfil"], "material": d["material"], "tipo_perfil": codigo, "height": h, "width": b,
         "tipo_material": "CONCRETE" if re.match(r"C\d|FCK", d["material"]) else "STEEL",
         "id": d.get("id", ""), "tipo": d.get("tipo", ""), "pavimento": d.get("pavimento", "")}
    if d["classe"] == "ContourPlate":
        c = d["contorno"]
        s.update(contorno=[{"p": q, "chanfro": "CHAMFER_NONE"} for q in c], linha=c, eixo_x=[1, 0, 0], eixo_y=[0, 1, 0],
                 minimo=[min(q[0] for q in c), min(q[1] for q in c), min(q[2] for q in c) - h / 2],
                 maximo=[max(q[0] for q in c), max(q[1] for q in c), max(q[2] for q in c) + h / 2])
    else:
        a, f = d["inicio"], d["fim"]
        c = sum((q - r) ** 2 for q, r in zip(a, f)) ** 0.5
        x = [(q - r) / c for q, r in zip(f, a)]
        y = d.get("altura") or [-1, 0, 0]
        m = sum(p * q for p, q in zip(x, y))
        y = [q - m * p for p, q in zip(x, y)]
        c = sum(q * q for q in y) ** 0.5
        y = [q / c for q in y]
        z = [x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]]
        meia = [abs(p) * h / 2 + abs(q) * b / 2 for p, q in zip(y, z)]
        s.update(linha=[a, f], inicio=a, fim=f, eixo_x=x, eixo_y=y, minimo=[min(p, q) - k for p, q, k in zip(a, f, meia)],
                 maximo=[max(p, q) + k for p, q, k in zip(a, f, meia)], tipo_viga="COLUMN" if d["classe"] == "Pilar" else "BEAM")
    s["cortes"] = [_peca(c) for c in d.get("cortes", ())]
    return s


def leitura(envio, identificada=True):
    """`identificada=False`: como se o modelo tivesse nascido no Tekla."""
    m = envio["malha"]
    pecas = [_peca(p) for p in envio["pecas"]]
    if not identificada:
        for p in pecas:
            p.update(id="", tipo="", pavimento="")
    return {"formato": "estructo-tekla", "versao": 1, "tekla": {"modelo": "EST-TEKLA-01.db1"}, "pecas": pecas, "avisos": [], "perfis": [],
            "malhas": [{"id": "Estructo" if identificada else "", "origem": [0, 0, 0], "eixo_x": [1, 0, 0], "eixo_y": [0, 1, 0],
                        **{k: m[k] for k in ("x", "y", "z", "rotulo_x", "rotulo_y", "rotulo_z")}}],
            "outros": {"Reinforcement": 0, "BoltGroup": 0, "BaseWeld": 0}}


def edificio_metalico():
    base, topo = Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Mezanino", 4.0, 4.0, "Mezanino")
    e = Edificio("OBRA-1", pavimentos=[base, topo])
    for k, (x, y, a) in enumerate(((0, 0, 0.0), (6, 0, 0.0), (6, 5, math.pi / 2), (0, 5, math.pi / 2)), start=1):
        e.pilares.append(Pilar(f"P{k}", x=float(x), y=float(y), angulo=a, nasce_pavimento_id=base.id, morre_pavimento_id=topo.id,
                               lances=[LancePilar(topo.id, perfil="W 200 × 35,9")]))
    topo.vigas = [Viga("V1", perfil="W 310 × 38,7", pontos=[(0.0, 0.0), (6.0, 0.0)]),
                  Viga("V2", perfil="U 200 × 50 × 3,00", pontos=[(6.0, 5.0), (0.0, 5.0)], dfs=0.05),
                  Viga("V3", perfil="U 200 × 50 × 3,00", pontos=[(0.0, 0.0), (0.0, 5.0)])]
    e.barras_metalicas = [bm.BarraMetalica(f"B{k}", inicio=a, fim=b, perfil=p, angulo=g, funcao=f) for k, (a, b, p, g, f) in enumerate((
        ((0.0, 0.0, 4.0), (3.0, 0.0, 5.0), "Ue 200 × 75 × 25 × 3,00", 0.0, "Banzo"),
        ((6.0, 0.0, 4.0), (3.0, 0.0, 5.0), 'L 2" × 1/4"', 0.3, "Diagonal"),
        ((3.0, 0.0, 5.0), (3.0, 5.0, 5.0), "U 200 × 50 × 3,00", 1.2, "Terça"),
        ((0.0, 0.0, 0.0), (0.0, 5.0, 4.0), "TC 60,30 × 2,00", 0.0, "Contraventamento"),
        ((6.0, 5.0, 4.0), (6.0, 0.0, 0.0), "TR 100 × 50 × 3,00", -0.5, "Contraventamento")), start=1)]
    return e
