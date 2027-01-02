"""IFC.1: o que a laje do IFC leva além do contorno: a fôrma da nervurada e da treliçada, as cargas e o fck. Sem Qt."""
from __future__ import annotations

import itertools
import re
from dataclasses import replace

import numpy as np

from estructo.bim import edificio_ifc_geometria as gm
from estructo.modelo.elementos import CargaAplicada, NervuraLaje
from estructo.modelo.formas_nervura import FormaNervura

OCA = 0.90               # volume ÷ (área × altura) abaixo disto: a laje tem vazios no arquivo
KG_POR_M3 = 9.80665e-3    # kN/m³


def completar(montagem, pav, laje, pecas) -> None:
    g = next((p.medidas for p in pecas if p.medidas), {})
    tipo = str(g.get("Tipo", ""))
    if tipo in ("Treliçada", "Nervurada") and g.get("Altura_Nervura"):
        _com_enchimento(montagem, pav, laje, g, tipo, pecas)
    elif not g and not laje.rampa:
        _oca(montagem, pav, laje, pecas)
    valor = g.get("Carga_distribuida")
    if valor:
        cargas(montagem, pav, laje, float(valor) / 1000.0, str(g.get("Carga_tipo") or ""))


def cargas(montagem, pav, laje, total: float, codigo: str) -> None:
    """A carga da laje, que o arquivo dá somada (kN/m²). Com o código na tabela de cargas do escritório, as duas parcelas dela; sem ele, toda como
    permanente (D-4590), que é o lado seguro nas flechas ao longo do tempo e na estabilidade global, com aviso."""
    parcelas = montagem.tabela_de_cargas.get(codigo) if codigo else None
    if parcelas and abs(sum(parcelas) - total) <= 0.03 * total:
        for natureza, v in zip(("Permanente", "Variável"), parcelas):
            if v > 0:
                laje.cargas.append(CargaAplicada(natureza, round(total * v / sum(parcelas), 3), f"{codigo}, do IFC"))
        return
    laje.cargas.append(CargaAplicada("Permanente", round(total, 3), f"{codigo or 'Carga'}, do IFC (permanente + variável)"))
    montagem.sem_parcelas.setdefault(codigo, []).append(f"{pav.nome} {laje.nome}")


def _com_enchimento(montagem, pav, laje, g: dict, tipo: str, pecas) -> None:
    """A fôrma pelas medidas do arquivo, na convenção da leitura do LDF (`tqs.importar_ldf._nervura`, D-99 e D-792)."""
    from estructo.modelo import enchimentos as en
    from estructo.modelo.contorno_lajes import secoes_dos_pilares
    altura, capa, angulo = float(g["Altura_Nervura"]), float(g.get("Capa") or 0.05), float(g.get("Angulo") or 0.0)
    nome, fabricante = str(g.get("Nome_Enchimento") or laje.nome), str(g.get("Fabricante") or "IFC")
    medida = {}
    for d in ("X", "Y"):
        inferior, vazio = float(g.get(f"Largura_inferior_{d}") or 0.0), float(g.get(f"Distancia_inferior_{d}") or 0.0)
        superior = float(g.get(f"Largura_superior_{d}") or inferior)
        medida[d] = inferior, vazio, superior
    if tipo == "Treliçada":
        bloco = re.search(r"([\d.]+)\s*/\s*([\d.]+)\s*/\s*([\d.]+)", nome)
        base = float(g.get("Largura_vigota") or 0.13)
        largura, comprimento = (float(bloco[2]) / 100.0, float(bloco[3]) / 100.0) if bloco else (0.40, 1.00)
        passo = _passo_das_nervuras(pecas, capa, laje, angulo) or largura + 0.09
        nervura = max(passo - largura, 0.05)
        forma = FormaNervura(nome, fabricante, "unidirecional", altura, passo, passo - min(base, passo / 2), passo - nervura, comprimento=comprimento)
    else:
        (ix, vx, sx), (iy, vy, sy) = medida["X"], medida["Y"]
        ex, ey = (v + (i + s) / 2 if v > 0 else 0.0 for i, v, s in ((ix, vx, sx), (iy, vy, sy)))
        if ex > 0 and ey > 0:
            forma = FormaNervura(nome, fabricante, "bidirecional", altura, ey, ey - iy, ey - sy, ex, ex - ix, ex - sx)
        elif max(ex, ey) > 0:
            e, i, s = (ex, ix, sx) if ex > 0 else (ey, iy, sy)
            forma = FormaNervura(nome, fabricante, "unidirecional", altura, e, e - i, e - s)
            angulo += 90.0 if ex > 0 else 0.0
        else:
            montagem.relatorio.avisos.append(f"{pav.nome} {laje.nome}: {tipo.lower()} sem as medidas da nervura; entrou como maciça")
            return
    laje.tipo, laje.espessura = tipo, round(capa + altura, 3)
    laje.nervura = NervuraLaje(forma, capa, angulo, float(g.get("Enchimento") or 0.0) * KG_POR_M3)
    criterios = montagem.criterios_de_enchimento(tipo)
    laje.nervura.distribuicao = dict(vars(replace(criterios, fracionamento=en.FRACIONAMENTOS[2])))
    vigas, pilares, aberturas = en.obstaculos_da_planta(montagem.e, pav.id)
    try:
        laje.nervura.vazios = en.distribuir(laje.contorno, forma, angulo, replace(criterios, fracionamento=en.FRACIONAMENTOS[2]), [*laje.furos, *aberturas], vigas,
                                            pilares or secoes_dos_pilares(montagem.e, pav.id))
    except (ValueError, ZeroDivisionError) as erro:
        montagem.relatorio.avisos.append(f"{pav.nome} {laje.nome}: os blocos não foram distribuídos ({erro})")


def _passo_das_nervuras(pecas, capa: float, laje, angulo: float) -> float | None:
    """O passo medido no corpo das nervuras do arquivo: a distância mais repetida entre os eixos delas, no corte a meia altura."""
    corpo = min(pecas, key=lambda p: p.z[0])
    z0, z1 = corpo.z
    meio = gm.corte(corpo.vertices, corpo.triangulos, 2, z0 + 0.8 * (min(z1, max(p.z[1] for p in pecas) - capa) - z0))
    furos = [q for p in gm._poligonos(meio) for q in p.interiors] if not meio.is_empty else []
    if len(furos) < 2:
        return None
    a = np.radians(angulo)
    lado = sorted({round(float(-np.sin(a) * np.mean(np.array(q.coords)[:-1, 0]) + np.cos(a) * np.mean(np.array(q.coords)[:-1, 1])), 3) for q in furos})
    passos = [round(b - c, 3) for c, b in itertools.pairwise(lado) if 0.30 < b - c < 1.0]
    return max(set(passos), key=passos.count) if passos else None


def _oca(montagem, pav, laje, pecas) -> None:
    area = gm.projecao(pecas[0].vertices, pecas[0].triangulos)
    from estructo.bim.edificio_ifc_montagem import _espessura_vertical
    real = sum(_espessura_vertical(p, area) for p in pecas)
    if real < OCA * laje.espessura:
        montagem.relatorio.avisos.append(f"{pav.nome} {laje.nome}: a laje do arquivo tem vazios ou espessura variável, sem dizer a fôrma; entrou como maciça de "
                                         f"{laje.espessura * 100:.0f} cm. Acerte a espessura ou aplique os enchimentos.")
