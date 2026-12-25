"""O envio diante do que já está no modelo do Tekla (TK.2): o que é atualizado, o que fica como está lá e o que não se cria em dobro. Sem Qt.

- A peça mudada no Tekla depois do último envio fica como está lá, a não ser que se peça para substituir.
- A peça feita no Tekla, no mesmo lugar de uma do edifício, é a mesma peça: não se cria outra. Só a seção acompanha o Estructo; a
  posição, os cortes e as ligações feitas nela ficam.
- A peça de outra obra do Estructo no mesmo lugar passa a ser deste edifício (o edifício importado do modelo e enviado a ele).
"""
from __future__ import annotations

import math

from shapely.geometry import MultiPoint, Polygon

from estructo.tekla.marca import _normal, iguais, marca
from estructo.tekla.receber import Peca, _Leitura, _m
from estructo.tekla.simular import leitura

AO_LADO = 0.10            # m: afastamento entre os eixos de duas barras no mesmo lugar
PARALELAS = 0.999
JUNTAS = 0.50             # parte da menor que fica dentro da outra


def mudou_no_tekla(lida: dict) -> bool:
    return bool(lida.get("base")) and not iguais(marca(lida), lida["base"])


def no_mesmo_lugar(a, b, c, d) -> bool:
    """Os segmentos a-b e c-d (3D) na mesma reta, um dentro do outro pela metade do menor."""
    m, n = math.dist(a, b), math.dist(c, d)
    if min(m, n) < 1e-6:
        return False
    u = [(q - p) / m for p, q in zip(a, b)]
    if abs(sum(p * (s - r) / n for p, r, s in zip(u, c, d))) < PARALELAS:
        return False
    s = [sum(p * (q - r) for p, q, r in zip(u, z, a)) for z in (c, d)]
    lado = max(math.sqrt(max(math.dist(z, a) ** 2 - t * t, 0.0)) for z, t in zip((c, d), s))
    return lado <= AO_LADO and min(m, max(s)) - max(0.0, min(s)) >= JUNTAS * min(m, n)


class _Lugar:
    """Onde a peça está, seja de que tipo for (também as que a importação não traz, como blocos e estacas)."""

    def __init__(self, d: dict):
        self.dados, self.id = d, d.get("id") or ""
        self.topo = d["maximo"][2] / 1000.0
        self.planta = _planta(d) if d.get("classe") == "ContourPlate" else None
        self.linha = [_m(q) for q in d.get("linha", ())]

    def junto(self, outro: _Lugar) -> bool:
        if (self.planta is None) != (outro.planta is None):
            return False
        if self.planta is None:
            return no_mesmo_lugar(self.linha[0], self.linha[-1], outro.linha[0], outro.linha[-1])
        return abs(self.topo - outro.topo) <= AO_LADO and self.planta.intersects(outro.planta) and (
            self.planta.intersection(outro.planta).area >= JUNTAS * min(self.planta.area, outro.planta.area))


def _planta(d: dict) -> Polygon:
    pontos = [_m(q["p"]) for q in d.get("contorno", ())]
    n = _normal(pontos)
    if abs(n[2]) > 0.9999:
        return Polygon([p[:2] for p in pontos]).buffer(0)
    e = float(d.get("height") or 0.0) / 2000.0 or 0.005                  # a placa em pé ocupa em planta a espessura dela
    return MultiPoint([(p[0] + s * e * n[0], p[1] + s * e * n[1]) for p in pontos for s in (-1, 1)]).convex_hull


def _pecas(dados: dict) -> dict[int, Peca]:
    """As peças com a seção entendida, pelo dicionário lido."""
    r = _Leitura(dados, "")
    return {id(p.dados): p for p in (*r.pilares, *r.vigas, *r.lajes, *r.barras)}


def casar(envio: dict, sem_catalogo: dict, lido: dict, substituir: bool = False) -> dict:
    """O envio pronto para `gravar`. `sem_catalogo`: o mesmo envio com os nomes paramétricos, para medir as seções."""
    lidas = {d["id"]: d for d in lido.get("pecas", ()) if d.get("id")}
    ids = {d["id"] for d in envio["pecas"]}
    livres = [_Lugar(d) for d in lido.get("pecas", ()) if d.get("id") not in ids]
    simulado = leitura(sem_catalogo) if livres else {"pecas": []}
    daqui = {d["id"]: _Lugar(d) for d in simulado["pecas"]}
    secao = {**_pecas(simulado), **_pecas(lido)} if livres else {}
    pecas, manter, mudadas, secoes, avisos = [], [], [], {}, []
    reconhecidas = 0
    tomadas: set[str] = set()
    for d in envio["pecas"]:
        lida = lidas.get(d["id"])
        if lida is not None:
            if not substituir and mudou_no_tekla(lida):
                manter.append(d["id"])
                mudadas.append(d["nome"])
            else:
                pecas.append(d)
            continue
        p = daqui.get(d["id"])
        iguais_a = [q for q in livres if p.junto(q)] if p is not None else []
        do_tekla = [q for q in iguais_a if not q.id]
        if do_tekla:
            reconhecidas += 1
            pares = [(secao.get(id(p.dados)), secao.get(id(q.dados))) for q in do_tekla]
            pares = [(a, b, _secao(d, a, b)) for a, b in pares if a is not None and b is not None]
            for _a, b, nova in pares if all(n for *_q, n in pares) else ():          # com placas empilhadas, basta uma igual
                antes = secoes.setdefault(b.dados["guid"], nova)
                if (antes["perfil"], antes["material"]) != (nova["perfil"], nova["material"]):
                    avisos.append(f"{d['nome']}: a peça feita no Tekla passa por mais de um trecho com seções diferentes; ficou a do primeiro.")
            continue
        outra = next((q for q in iguais_a if q.dados["guid"] not in tomadas), None)
        if outra is not None:
            tomadas.add(outra.dados["guid"])
            d = {**d, "guid": outra.dados["guid"]}
        pecas.append(d)
    return {**envio, "pecas": pecas, "manter": manter, "secoes": list(secoes.values()), "avisos": [*envio["avisos"], *avisos],
            "mudadas_no_tekla": sorted(set(mudadas)), "reconhecidas": reconhecidas}


def _secao(d: dict, p: Peca, q: Peca) -> dict | None:
    """A seção do edifício para a peça feita no Tekla; None quando já é a mesma."""
    from estructo.tekla import perfis as tp
    perfil = d["perfil"]
    if p.contorno:
        igual = abs((p.z1 - p.z0) - (q.z1 - q.z0)) < 0.001
    elif p.secao[0] == q.secao[0] == "Retangular":
        cruzada = abs(sum(a * b for a, b in zip(p.y, q.y))) < 0.5         # o b de uma na direção do h da outra
        b, h = (p.secao[2], p.secao[1]) if cruzada else p.secao[1:]
        igual = abs(b - q.secao[1]) < 0.001 and abs(h - q.secao[2]) < 0.001
        perfil = "*".join(reversed(perfil.split("*"))) if cruzada else perfil
    elif "Poligonal" in (p.secao[0], q.secao[0]):
        igual = p.secao[0] == q.secao[0]
    else:
        igual = p.secao == q.secao
    fck = p.concreto and tp.fck_do_material(d["material"]) != tp.fck_do_material(q.dados.get("material", ""))
    if igual and not fck:
        return None
    return {"guid": q.dados["guid"], "nome": d["nome"], "perfil": q.dados["perfil"] if igual else perfil, "material": d["material"] if fck else ""}
