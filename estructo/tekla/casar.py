"""O envio diante do que já está no modelo do Tekla (TK.2): o que é atualizado, o que fica como está lá e o que não se cria em dobro. Sem Qt.

- A peça mudada no Tekla depois do último envio fica como está lá, a não ser que se peça para substituir.
- A peça feita no Tekla, no mesmo lugar de uma do edifício, é a mesma peça: não se cria outra. Só a seção acompanha o Estructo; a
  posição, os cortes e as ligações feitas nela ficam.
- A peça de outra obra do Estructo no mesmo lugar passa a ser deste edifício (o edifício importado do modelo e enviado a ele).
- A peça que o modelo já teve e que foi apagada no Tekla não é criada de novo, a não ser que se peça para substituir (TK.2b).
"""
from __future__ import annotations

import math

import numpy as np
from shapely.geometry import MultiPoint, Polygon

from estructo.tekla import curvas, ligacoes
from estructo.tekla.marca import _normal, cantos, chapa_de_aco, espessura_da_chapa, iguais, marca
from estructo.tekla.receber import Peca, _Leitura, _m
from estructo.tekla.simular import leitura
from estructo.tekla.vinculo import chave_da_peca, identificar, ligada

AO_LADO = 0.10            # m: afastamento entre os eixos de duas barras no mesmo lugar
PARALELAS = 0.999
JUNTAS = 0.50             # parte da menor que fica dentro da outra


def mudou_no_tekla(lida: dict) -> bool:
    return bool(lida.get("base")) and not iguais(marca(lida), lida["base"])


def _chave(ident: str) -> tuple[str, str]:
    """O elemento e a ocorrência do pavimento; o pilar e a barra feitos no Tekla são ligados sem a ocorrência."""
    elemento, ocorrencia, _t = chave_da_peca(ident)
    return elemento, "" if ocorrencia.startswith(":") else ocorrencia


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
        self.dados, self.id = d, d.get("id") or d.get("id_alheio") or ""
        self.ligada_a = {_chave(i) for i in d.get("vinculo") or ()}
        self.topo = d["maximo"][2] / 1000.0
        self.planta = _planta(d) if d.get("classe") == "ContourPlate" else None
        self.linha = [_m(q) for q in d.get("linha", ())]
        self.arco = [_m(q) for q in d.get("arco", ())]

    def e_de(self, ident: str) -> bool:
        elemento, ocorrencia = _chave(ident)
        return (elemento, ocorrencia) in self.ligada_a or (elemento, "") in self.ligada_a

    def junto(self, outro: _Lugar) -> bool:
        if (self.planta is None) != (outro.planta is None):
            return False
        if self.arco or outro.arco:                                      # AS.4m: a barra reta na corda do arco não é a curva
            return bool(self.arco and outro.arco) and curvas.no_mesmo_lugar(self.arco, outro.arco)
        if chapa_de_aco(self.dados) or chapa_de_aco(outro.dados):
            return self._mesma_chapa(outro)
        if self.planta is None:
            return no_mesmo_lugar(self.linha[0], self.linha[-1], outro.linha[0], outro.linha[-1])
        return abs(self.topo - outro.topo) <= AO_LADO and self.planta.intersects(outro.planta) and (
            self.planta.intersection(outro.planta).area >= JUNTAS * min(self.planta.area, outro.planta.area))

    def _mesma_chapa(self, outro: _Lugar) -> bool:
        """TK.5: a chapa de aço só é a mesma que outra no mesmo plano, com espessura parecida e pela metade dentro dela.
        O contorno pode estar no meio ou na face: até meia espessura. Duas chapas encostadas ficam a uma espessura inteira."""
        a, b = self.dados, outro.dados
        if not (chapa_de_aco(a) and chapa_de_aco(b)):
            return False
        p, q = (np.array(cantos(x["contorno"])) for x in (a, b))
        n = np.array(_normal(p))
        t, w = (espessura_da_chapa(x) for x in (a, b))
        if abs(float(n @ np.array(_normal(q)))) < PARALELAS or np.abs((q - p[0]) @ n).max() > 0.4 * (t + w) or not 0.5 <= t / max(w, 0.1) <= 2.0:
            return False
        u = np.cross(n, np.eye(3)[int(np.argmin(np.abs(n)))])
        u = u / np.linalg.norm(u)
        f, g = (Polygon((x - p[0]) @ np.column_stack([u, np.cross(n, u)])).buffer(0) for x in (p, q))
        return f.intersection(g).area >= JUNTAS * max(f.area, g.area)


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


def casar(envio: dict, sem_catalogo: dict, lido: dict, substituir: bool = False, conhecidas: dict | None = None) -> dict:
    """O envio pronto para `gravar`. `sem_catalogo`: o mesmo envio com os nomes paramétricos, para medir as seções.
    `conhecidas`: as peças do modelo que o edifício guarda (`vinculo.pecas_do_modelo`)."""
    conhecidas = conhecidas or {}
    lido = identificar(lido, conhecidas)
    no_modelo = {d.get("guid") for d in lido.get("pecas", ())}
    sumidas = {i for g, k in conhecidas.items() if g not in no_modelo for i in k["ids"]}
    sumidos = {_chave(i) for g, k in conhecidas.items() if g not in no_modelo and k.get("marca") is not None for i in k["ids"]}
    lidas = {d["id"]: d for d in lido.get("pecas", ()) if d.get("id")}
    ids = {d["id"] for d in envio["pecas"]}
    livres = [_Lugar(d) for d in lido.get("pecas", ()) if d.get("id") not in ids]
    simulado = leitura(sem_catalogo) if livres else {"pecas": []}
    daqui = {d["id"]: _Lugar(d) for d in simulado["pecas"]}
    secao = {**_pecas(simulado), **_pecas(lido)} if livres else {}
    pecas, manter, mudadas, apagadas, secoes, avisos = [], [], [], [], {}, []
    ligadas: dict[str, dict] = {}
    feitas_la: dict[str, str] = {}                                        # peça daqui → GUID da feita no Tekla, que recebe as armaduras
    reconhecidas = 0
    tomadas: set[str] = set()
    for d in envio["pecas"]:
        lida = lidas.get(d["id"])
        if lida is not None:
            if not substituir and mudou_no_tekla(lida):
                manter.append(d["id"])
                mudadas.append(d["nome"])
            else:
                pecas.append({**d, "guid": lida["guid"]} if lida.get("guid") else d)
            continue
        p = daqui.get(d["id"])
        iguais_a = [q for q in livres if p.junto(q)] if p is not None else []
        do_tekla = [q for q in iguais_a if not q.id]
        movidas = [q for q in livres if q.e_de(d["id"])] if not iguais_a else []
        mudou_aqui = [q for q in movidas if p is not None and bool(q.arco) != bool(p.arco) and not mudou_no_tekla(q.dados)]
        if mudou_aqui:                                                    # AS.4m: a barra feita no Tekla que aqui se curvou, ou se endireitou
            movidas = [q for q in movidas if q not in mudou_aqui]
            avisos.append(f"{d['nome']}: mudou de forma; a peça antiga ficou no Tekla, apague-a lá.")
        if do_tekla or movidas:
            reconhecidas += 1
            como_la = not substituir and any(mudou_no_tekla(q.dados) for q in do_tekla) or bool(movidas)
            if como_la:
                mudadas.append(d["nome"])
            for q in do_tekla or movidas:
                g = q.dados.get("guid")
                nova = ligada([], q.dados) if not como_la else {"ids": [], "envio": "", "marca": q.dados.get("base") or ["", ""]}
                if g:
                    ligadas.setdefault(g, nova)["ids"].append(":".join(d["id"].split(":")[:3]).split("~")[0])
            if como_la:
                continue
            if do_tekla[0].dados.get("guid"):
                feitas_la[d["id"]] = do_tekla[0].dados["guid"]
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
            if not substituir and mudou_no_tekla(outra.dados):
                manter.append(outra.id)
                mudadas.append(d["nome"])
                continue
            d = {**d, "guid": outra.dados["guid"]}
        elif not substituir and (d["id"] in sumidas or {_chave(d["id"]), (_chave(d["id"])[0], "")} & sumidos):
            apagadas.append(d["nome"])
            continue
        pecas.append(d)
    for g, s in secoes.items():
        if g in ligadas:                                                  # a seção que o Tekla vai receber agora
            q = next(x.dados for x in livres if x.dados.get("guid") == g)
            ligadas[g]["marca"] = marca({**q, "perfil": s["perfil"], "material": s["material"] or q.get("material", "")})
    feito = {**envio, "pecas": pecas, "manter": manter, "secoes": list(secoes.values()), "avisos": [*envio["avisos"], *avisos],
            "mudadas_no_tekla": sorted(set(mudadas)), "apagadas_no_tekla": sorted(set(apagadas)), "reconhecidas": reconhecidas, "ligadas": ligadas,
            "feitas_la": feitas_la}
    return ligacoes.nas_pecas_do_envio(feito, lido, substituir)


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
