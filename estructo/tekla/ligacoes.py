"""As ligações da estrutura metálica no Tekla (TK.5, D-3331): chapas, parafusos, chumbadores e soldas nativos, e o que elas tiram dos perfis.
Sem Qt.

A chapa vai como placa (`ContourPlate`), com os furos de graute como cortes. O grupo de parafusos vai como grupo do Tekla, um para cada conjunto
de peças que ele aperta: é ele que fura as peças. O chumbador, que o Tekla não tem como parafuso, vai como barra redonda, com o gancho, e o furo dele
na chapa é um corte. Cada solda une duas peças. As medidas são em mm.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict

import numpy as np
from shapely.geometry import Polygon

from estructo.modelo import pecas_soldadas as ps
from estructo.tekla import perfis as tp
from estructo.tekla.vinculo import chave_da_peca

CHAPA, CHUMBADOR = "Chapa metálica", "Chumbador"
COR_CHAPA, COR_CHUMBADOR = "8", "9"
SOBRA = 20.0              # mm: o corte passa das faces da peça
TOL = 0.0015              # m: duas chapas ou dois furos no mesmo lugar
NA_ESPESSURA = 0.0025     # m: o componente do Tekla deixa até uns 2 mm entre a chapa e o apoio
NO_EIXO = 60.0            # mm: do ponto do recorte ao eixo da peça a que ele pertence
TOTAL, PARCIAL = ("BEVEL", "V_BUTT", "J_BUTT", "U_BUTT", "SQUARE_BUTT"), ("PARTIAL", "BROAD_ROOT")       # os tipos de solda do Tekla
FOLGA_DO_RAIO = 0.05      # mm: no gancho os dois arcos tomam o trecho todo; sem folga, o arredondamento do contorno deixa a peça sem sólido no Tekla
FOLGA_DO_ARCO = 1.25      # mm: do fim do arco do recorte à mesa; no U, com 1,25 mm o Tekla corta certo, e com 0,25 mm sobra mesa (27/12/2026)
NORMAS = {"ASTM A325": "A325", "ASTM A490": "A490", "ASTM A307": "A307"}


def _mm(p) -> list[float]:
    return [round(1000.0 * float(c), 3) + 0.0 for c in p]


def chapas(envio) -> None:
    from estructo.geometria.pecas_de_aco import com_os_oblongos, furos_da_chapa, furos_dos_parafusos, pegas
    e = envio.e
    por_id = {c.id: c for c in e.chapas_metalicas}
    dos_chumbadores = so_com_parafusos(e, [g for g in e.parafusos_metalicos if g.tipo != ps.PARAFUSO])
    dos_parafusos = so_com_parafusos(e, [g for g in e.parafusos_metalicos if g.tipo == ps.PARAFUSO])
    dobradas = [c.nome for c in por_id.values() if c.dobras]             # AS.7: o contorno aberto não é o da peça no espaço
    if dobradas:
        envio.avisos.append(f"Chapas dobradas não vão ao Tekla: {', '.join(sorted(dobradas))}.")
    sem_trabalho = [c.nome for c in por_id.values() if not c.dobras and ps.trabalhada(com_os_oblongos(e, c))]
    if sem_trabalho:
        envio.avisos.append(f"Chapas que foram ao Tekla sem os chanfros de solda, os furos oblongos e escareados e as aberturas: {', '.join(sorted(sem_trabalho))}.")
    if any(i not in por_id for g in e.parafusos_metalicos for i, *_r in g.oblongos):
        envio.avisos.append("Furos oblongos de perfis foram ao Tekla redondos.")
    so_furos = [g.nome for g in e.parafusos_metalicos if g.so_furo and any(i not in por_id for x in pegas(e, g) for i in x.ids)]      # AS.7d
    if so_furos:
        envio.avisos.append(f"Furos sem parafuso dos perfis não foram ao Tekla: {', '.join(sorted(so_furos))}.")
    em_bisel = sorted(c.nome for c in por_id.values() if c.biseis)
    if em_bisel:
        envio.avisos.append(f"Chapas que foram ao Tekla com a borda no esquadro, sem o bisel: {', '.join(em_bisel)}.")
    for c in por_id.values():
        if c.dobras:
            continue
        meio = sum(c.faixa) / 2
        # o parafuso do Tekla já fura a chapa; aqui vão os outros furos
        parafusos = furos_dos_parafusos(dos_parafusos, c)
        furos = [f for f in furos_da_chapa(dos_chumbadores, c) if not any(math.dist(f[:2], q[:2]) < 0.002 for q in parafusos)]
        material = tp.aco_no_tekla(c.aco, envio.catalogo)
        fora = (abs(c.faixa[1] - c.faixa[0]) / 2) + SOBRA / 1000.0
        pav = ps.pavimento_de(e, c)
        envio.pecas.append({
            "id": f"{c.id}:{pav}:1", "tipo": CHAPA, "nome": c.nome, "pavimento": envio.niveis.get((pav, 1), ""), "cor": COR_CHAPA,
            "classe": "ContourPlate", "perfil": f"PL{c.espessura:g}", "material": material, "contorno": [_mm(c.ponto(x, y, meio)) for x, y in c.contorno],
            "volume": round(1e9 * (c.area - sum(math.pi * (d / 2000.0) ** 2 for _x, _y, d in furos)) * c.espessura / 1000.0),
            "cortes": [{"classe": "Viga", "nome": envio.FURO, "material": material, "perfil": f"D{d:g}", "inicio": _mm(c.ponto(x, y, meio - fora)),
                        "fim": _mm(c.ponto(x, y, meio + fora))} for x, y, d in furos]})


def so_com_parafusos(edificio, grupos) -> _Vista:
    """O edifício só com estes grupos de parafusos, para as contas de furos."""
    return _Vista(edificio, grupos)


class _Vista:
    def __init__(self, edificio, grupos):
        self._e, self.parafusos_metalicos = edificio, grupos

    def __getattr__(self, nome):
        return getattr(self._e, nome)


def recortes(envio) -> None:
    """Os recortes das mesas nas pontas dos perfis e as aberturas na alma (MET.42d), como cortes das peças já montadas."""
    from estructo.modelo.ligacoes_modelo import dos_perfis
    ligadas, barras = dos_perfis(envio.e), {b.id: b for b in envio.e.barras_metalicas}
    for d in envio.pecas:
        ident = chave_da_peca(d["id"])[0]
        x = ligadas.get(ident)
        if x is None or not (x.recortes or x.vazios) or d["classe"] == "ContourPlate" or d.get("arco"):
            continue
        a, b = np.array(d["inicio"]), np.array(d["fim"])
        c = float(np.linalg.norm(b - a))
        u = (b - a) / c
        perfil = tp.pm.perfil((barras.get(ident) or envio.elementos[ident]).perfil)
        v = _altura(d, u, perfil.forma)
        for p, q, v0, v1, raio in x.vazios:
            (sp, fora), (sq, _fora) = ((float((k - a) @ u), float(np.linalg.norm(k - a - ((k - a) @ u) * u))) for k in (1000.0 * np.array(p), 1000.0 * np.array(q)))
            if fora > NO_EIXO or min(sp, sq) < 0.0 or max(sp, sq) > c:
                continue                                             # é de outro trecho ou de outra repetição do pavimento
            cantos = [a + i * u + 1000.0 * j * v for i, j in ((sp, v0), (sq, v0), (sq, v1), (sp, v1))]
            corte = {"classe": "ContourPlate", "nome": envio.FURO, "material": d["material"], "perfil": "PL1000",
                     "contorno": [[round(float(k), 3) + 0.0 for k in r] for r in cantos]}
            # na redonda os quatro arcos se encontrariam no meio de cada lado: ficam um pouco menores
            raio = min(1000.0 * raio, min(abs(sq - sp), 1000.0 * (v1 - v0)) / 2 - FOLGA_DO_ARCO)
            if raio > 0.0:
                corte["raios"] = [round(raio, 2)] * 4
            d.setdefault("cortes", []).append(corte)
        for p, q, v0, v1, raio in x.recortes:
            p, q = (1000.0 * np.array(k, float) for k in (p, q))
            sp, sq = (float((k - a) @ u) for k in (p, q))         # da ponta da viga, `p`, ao fim do recorte, `q`
            if np.linalg.norm((p + q) / 2 - a - (sp + sq) / 2 * u) > NO_EIXO or max(sp, sq) < -1.0 or min(sp, sq) > c + 1.0:
                continue                                             # é de outro trecho ou de outra repetição do pavimento
            # o corte passa da ponta da peça, que na ponta fora do esquadro vai mais comprida até o plano que a corta
            if sp < sq:
                sp, sq = min(sp, -SOBRA), sq + (SOBRA if sq > c - 1.0 else 0.0)
            else:
                sp, sq = max(sp, c + SOBRA), sq - (SOBRA if sq < 1.0 else 0.0)
            em_cima = v0 + v1 > 0
            alma, fora = (1000.0 * v0, 1000.0 * v1 + SOBRA) if em_cima else (1000.0 * v1, 1000.0 * v0 - SOBRA)
            cantos = [a + i * u + j * v for i, j in ((sq, alma), (sp, alma), (sp, fora), (sq, fora))]
            corte = {"classe": "ContourPlate", "nome": envio.FURO, "material": d["material"], "perfil": "PL1000",
                     "contorno": [[round(float(k), 3) + 0.0 for k in r] for r in cantos]}
            # MET.28i: o canto de dentro, entre o fim do recorte e a borda da alma. O arco que acaba rente à mesa vai um pouco menor
            raio = min(1000.0 * raio, 1000.0 * (v1 - v0) - perfil.tf - FOLGA_DO_ARCO)
            if raio > 0.0:
                corte["raios"] = [round(raio, 2), 0.0, 0.0, 0.0]
            d.setdefault("cortes", []).append(corte)


def _altura(d: dict, u, forma: str) -> np.ndarray:
    """A altura da seção como é aqui, de onde se medem os recortes: no U, o Tekla a conta para o outro lado (`enviar.altura_no_tekla`)."""
    v = np.array(d["altura"], float)
    v = v - (v @ u) * u
    v = v / np.linalg.norm(v)
    return -v if forma in ("U", "Ue") else v


def chumbadores(envio) -> None:
    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.geometria.pecas_de_aco import pegas, raio_do_gancho, rosca_do_chumbador
    e = envio.e
    for g in e.parafusos_metalicos:
        if not g.chumbador:
            continue
        d, w = PARAFUSOS[g.diametro][0], -np.array(g.direcao, float)
        centro, pav = np.mean(np.array(g.lugares, float), axis=0), ps.pavimento_de(e, g)
        for k, (p, lugar) in enumerate(zip(pegas(e, g), g.lugares), start=1):
            o = 1000.0 * np.array(p.cabeca if p.trechos else lugar, float)
            base = -(1000.0 * p.espessura + g.graute)                    # a face do concreto, a partir do topo da chapa
            pontos = [o + (base + rosca_do_chumbador(g, 1000.0 * p.espessura)) * w, o + (base - g.embutimento) * w]
            dados = {"classe": "Pilar", "inicio": _p(pontos[0]), "fim": _p(pontos[1])}
            if g.tipo == ps.GANCHO:                                      # a meia volta do 3D (o pino da NBR 6118) e ponta de 2·d, para o meio do grupo
                pontos[1] = pontos[1] + d / 2 * w
                r = 1000.0 * centro - o
                r = r - (r @ w) * w
                r = r / np.linalg.norm(r) if np.linalg.norm(r) > 1.0 else _perpendicular(w)
                raio = raio_do_gancho(g)
                pontos += [pontos[1] + 2 * raio * r, pontos[1] + 2 * raio * r + (raio + 2 * d) * w]
                dados = {"classe": "PolyBeam", "contorno": [_p(q) for q in pontos], "raio": round(raio - FOLGA_DO_RAIO, 2)}
            envio.pecas.append({"id": f"{g.id}:{pav}:1:{k}", "tipo": CHUMBADOR, "nome": g.nome, "pavimento": envio.niveis.get((pav, 1), ""),
                                "cor": COR_CHUMBADOR, "perfil": f"D{d:g}", "material": tp.aco_no_tekla(g.classe, envio.catalogo), **dados})


def _p(q) -> list[float]:
    return [round(float(c), 3) + 0.0 for c in q]


def _perpendicular(w) -> np.ndarray:
    a = np.cross(np.eye(3)[int(np.argmin(np.abs(w)))], w)
    return a / np.linalg.norm(a)


# --- parafusos e soldas -------------------------------------------------------------------------------------------------
class _Pecas:
    """As peças do envio de cada elemento e a mais perto de um ponto (mm)."""

    def __init__(self, pecas):
        self.de = defaultdict(list)
        for d in pecas:
            self.de[chave_da_peca(d["id"])[0]].append((d["id"], *_eixo(d)))

    def perto(self, elemento: str, ponto) -> str | None:
        ponto = np.array(ponto, float)

        def longe(x):
            _i, a, b = x
            c = float((b - a) @ (b - a))
            t = min(1.0, max(0.0, float((ponto - a) @ (b - a)) / c)) if c else 0.0
            return float(np.linalg.norm(ponto - a - t * (b - a)))
        lista = self.de.get(elemento)
        return min(lista, key=longe)[0] if lista else None


def _eixo(d) -> tuple[np.ndarray, np.ndarray]:
    if "contorno" in d:
        c = np.mean(np.array(d["contorno"], float), axis=0)
        return c, c
    return np.array(d["inicio"], float), np.array(d["fim"], float)


def parafusos(envio) -> list[dict]:
    from estructo.aco.fabricacao import PARAFUSOS, polegadas
    from estructo.geometria.pecas_de_aco import comprimento, lendo, pegas
    e, onde, saida, soltos = envio.e, _Pecas(envio.pecas), [], []
    with lendo(e):
        for g in e.parafusos_metalicos:
            if g.tipo != ps.PARAFUSO:
                continue
            w, pav = np.array(g.direcao, float), ps.pavimento_de(e, g)
            grupos = defaultdict(list)
            for p, lugar in zip(pegas(e, g), g.lugares):
                o = 1000.0 * np.array(p.cabeca if p.trechos else lugar, float)
                ids = tuple(dict.fromkeys(i for t in p.trechos if (i := onde.perto(t[0], o + 1000.0 * (t[1] + t[2]) / 2 * w))))
                if not ids:
                    soltos.append(g.nome)
                    continue
                grupos[ids].append((float(o @ w), 1000.0 * p.espessura, o))
            for k, (ids, espessura, pontos) in enumerate(_em_planos(grupos), start=1):
                folga = g.largura_do_furo - PARAFUSOS[g.diametro][0]
                d = {"id": f"{g.id}:{pav}:1:{k}", "nome": g.nome, "diametro": PARAFUSOS[g.diametro][0], "folga": round(folga, 2),
                     "norma": norma_no_tekla(g.classe, PARAFUSOS[g.diametro][0], envio.catalogo), "comprimento": round(polegadas(comprimento(g, espessura / 1000.0)), 1),
                     "pega": round(espessura, 1), "pontos": [_p(q) for q in pontos], "direcao": [round(float(c), 9) + 0.0 for c in w], "pecas": list(ids)}
                saida.append({**d, "marca": _marca(d), "resumo": resumo_dos_parafusos(d)})
    if soltos:
        envio.avisos.append(f"Parafusos que não atravessam nenhuma peça não foram ao Tekla: {', '.join(sorted(set(soltos)))}.")
    return saida


def _em_planos(grupos):
    """(peças, maior espessura, pontos) dos parafusos com a cabeça no mesmo plano, até 3 mm."""
    for ids, lista in sorted(grupos.items()):
        lista = sorted(lista, key=lambda q: q[0])
        cortes = [0, *(k for k in range(1, len(lista)) if lista[k][0] - lista[k - 1][0] > 3.0), len(lista)]
        for a, b in zip(cortes, cortes[1:]):
            yield ids, max(q[1] for q in lista[a:b]), [q[2] for q in lista[a:b]]


def norma_no_tekla(classe: str, diametro: float, catalogo: dict | None) -> str:
    """O nome da norma do parafuso no catálogo do Tekla, que muda com o ambiente: a que tem a classe no nome e o diâmetro."""
    alvo = NORMAS.get(classe, classe)
    itens = [q for q in (catalogo or {}).get("parafusos") or () if alvo in q["norma"].upper().replace(" ", "").replace("-", "")]
    com = [q["norma"] for q in itens if abs(q["diametro"] - diametro) < 0.5]
    nomes = com or [q["norma"] for q in itens]
    return min(nomes, key=lambda n: (len(n), n)) if nomes else alvo


def soldas(envio) -> list[dict]:
    from estructo.aco.conjuntos_soldados import perna_minima
    e, onde, saida = envio.e, _Pecas(envio.pecas), []
    pontos = {c.id: 1000.0 * np.mean([c.ponto(x, y) for x, y in c.contorno], axis=0) for c in e.chapas_metalicas}
    for s in e.soldas_metalicas:
        for k, outra in enumerate(s.secundarias, start=1):
            # a chapa diz o lugar; entre dois perfis, o par de peças mais próximas
            q = pontos.get(outra, pontos.get(s.principal))
            if q is None:
                a, b = _mais_perto(onde.de.get(s.principal, ()), onde.de.get(outra, ()))
            else:
                a, b = onde.perto(s.principal, q), onde.perto(outra, q)
            if not a or not b:
                continue
            perna = (s.perna or perna_minima(e, s.principal, [outra])) if s.tipo == ps.FILETE else float(s.perna)
            lados = {ps.AO_LONGO: ps.DOIS_LADOS, ps.TRES_LADOS: ps.CONTORNO}.get(s.lados, s.lados)            # o Tekla não tem os do travejamento (D-4278)
            d = {"id": f"{s.id}::1:{k}", "nome": s.nome, "principal": a, "secundaria": b, "tipo": s.tipo, "perna": round(float(perna), 2), "lados": lados,
                 "obra": s.uniao == ps.OBRA, "composta": s.uniao == ps.COMPOSTA, "eletrodo": s.eletrodo}
            saida.append({**d, "marca": _marca(d), "resumo": _resumo_da_solda(d["perna"], lados, d["obra"], s.tipo, s.eletrodo)})
    return saida


def _mais_perto(aqui, la):
    def longe(par):
        (_i, a, b), (_j, c, d) = par
        return min(_ao_segmento(p, *s) for p, s in ((a, (c, d)), (b, (c, d)), (c, (a, b)), (d, (a, b))))
    pares = [(x, y) for x in aqui for y in la]
    if not pares:
        return None, None
    x, y = min(pares, key=longe)
    return x[0], y[0]


def _ao_segmento(p, a, b) -> float:
    c = float((b - a) @ (b - a))
    t = min(1.0, max(0.0, float((p - a) @ (b - a)) / c)) if c else 0.0
    return float(np.linalg.norm(p - a - t * (b - a)))


def _marca(d: dict) -> str:
    return hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()[:16]


def resumo_dos_parafusos(d: dict) -> str:
    """O lugar do grupo num texto curto, que a leitura refaz: quantos, o centro e o afastamento médio (mm), sem contar a posição ao longo do eixo,
    o diâmetro e a norma."""
    w = np.array(d["direcao"], float)
    w = w / np.linalg.norm(w)
    p = np.array(d["pontos"], float)
    p = p - np.outer(p @ w, w)
    c = p.mean(axis=0)
    return " ".join([str(len(p)), *(f"{x:.0f}" for x in c), f"{np.linalg.norm(p - c, axis=1).mean():.0f}", f"{float(d['diametro']):.0f}", str(d.get("norma") or "").replace(" ", "")[:20]])


def resumo_da_solda(d: dict) -> str:
    """O da lida do Tekla."""
    eletrodo = next((e for e in ps.ELETRODOS if e in str(d.get("eletrodo"))), "")
    return _resumo_da_solda(float(d.get("perna") or 0.0), lados_da_solda(d), d.get("obra"), tipo_de_solda(str(d.get("tipo") or "")), eletrodo)


def _resumo_da_solda(perna: float, lados: str, obra, tipo: str, eletrodo: str) -> str:
    return f"{perna:.1f} {ps.LADOS.index(lados)} {int(bool(obra))} {ps.TIPOS_DE_SOLDA.index(tipo)} {eletrodo}"


def tipo_de_solda(tipo: str) -> str:
    if any(t in tipo for t in PARCIAL):
        return ps.PARCIAL
    return ps.TOTAL if any(t in tipo for t in TOTAL) else ps.FILETE


def lados_da_solda(d: dict) -> str:
    return ps.CONTORNO if d.get("contorno") else ps.DOIS_LADOS if float(d.get("perna_embaixo") or 0.0) > 0 or (
        "NONE" not in str(d.get("tipo_embaixo") or "NONE")) else ps.UM_LADO


def mudou_no_tekla(d: dict) -> bool:
    """O grupo de parafusos ou a solda, lidos do Tekla, não é mais como foi enviado."""
    if not d.get("resumo"):
        return False
    if "pontos" not in d:
        return resumo_da_solda(d) != d["resumo"]
    a, b = resumo_dos_parafusos(d).split(), d["resumo"].split()
    return len(a) != len(b) or a[0] != b[0] or a[5:] != b[5:] or any(abs(float(p) - float(q)) > 1.5 for p, q in zip(a[1:5], b[1:5]))


def mesma_chapa(a: ps.ChapaMetalica, b: ps.ChapaMetalica, na_espessura: float = TOL) -> bool:
    """`na_espessura`: a folga (m) na direção da espessura, maior na chapa de um componente (NA_ESPESSURA)."""
    (pa, ta), (pb, tb) = ((np.array([x.ponto(*q, sum(x.faixa) / 2) for q in x.contorno]), x.espessura) for x in (a, b))
    if abs(ta - tb) > 0.11 or abs(float(np.dot(a.normal, b.normal))) < 0.99999:
        return False
    q = np.array([a.no_plano(p) for p in pb])
    if np.abs(q[:, 2] - sum(a.faixa) / 2).max() > na_espessura:
        return False
    return Polygon(a.contorno).exterior.hausdorff_distance(Polygon(q[:, :2]).exterior) < TOL


def mesmos_furos(a: ps.ChapaMetalica, b: ps.ChapaMetalica) -> bool:
    q = [(*a.no_plano(b.ponto(x, y))[:2], d) for x, y, d in b.furos]
    return len(a.furos) == len(q) and all(any(math.dist(f[:2], g[:2]) < TOL and abs(f[2] - g[2]) < 0.6 for g in q) for f in a.furos)


def mesmos_parafusos(a: dict, b: dict) -> bool:
    """Dois grupos nos mesmos lugares, seja qual for a posição ao longo do eixo."""
    w = np.array(a["direcao"], float)
    if len(a["pontos"]) != len(b["pontos"]) or abs(float(w @ np.array(b["direcao"], float))) < 0.999:
        return False
    p, q = (np.array(x["pontos"], float) for x in (a, b))
    d = p[:, None, :] - q[None, :, :]
    s = d @ w
    return bool(np.all(np.sqrt(np.maximum((d ** 2).sum(axis=2) - s ** 2, 0.0)).min(axis=1) < 2.0)) and float(np.abs(s).min()) < 100.0


def nas_pecas_do_envio(dados: dict, lido: dict, substituir: bool = False) -> dict:
    """O envio já casado com o modelo (`casar`), com os parafusos e as soldas nas peças que ele grava ou reconhece. A ligação que prende uma peça
    mudada ou apagada no Tekla fica como está lá, e o grupo ou a solda mudados lá também, a não ser com `substituir`. O que já foi feito no Tekla no
    mesmo lugar não vai em dobro."""
    if not any(dados.get(k) for k in ("parafusos", "soldas")) and not any(d.get("id") for k in ("parafusos", "soldas") for d in lido.get(k, ())):
        return dados
    enviadas, feitas_la, ficam = {p["id"] for p in dados["pecas"]}, dados.get("feitas_la") or {}, set()

    def peca(i):
        return {"id": i} if i in enviadas else {"id": i, "guid": feitas_la[i]} if i in feitas_la else None
    guids = {**{p["id"]: p["guid"] for p in lido.get("pecas", ()) if p.get("id") and p.get("guid")}, **feitas_la}
    mudadas = {d["id"] for k in ("parafusos", "soldas") for d in lido.get(k, ()) if d.get("id") and mudou_no_tekla(d)} if not substituir else set()
    de_la = [d for d in lido.get("parafusos", ()) if not d.get("id") and d.get("pontos")]
    pares = {frozenset((d.get("principal"), d.get("secundaria"))) for d in lido.get("soldas", ()) if not d.get("id")}

    def ja_esta(d) -> bool:
        if "pontos" in d:
            return any(mesmos_parafusos(d, q) for q in de_la)
        return frozenset(guids.get(d[c], d[c]) for c in ("principal", "secundaria")) in pares
    saida = {"parafusos": [], "soldas": []}
    for lista, campos in (("parafusos", ("pecas",)), ("soldas", ("principal", "secundaria"))):
        for d in dados.get(lista, ()):
            ids = d["pecas"] if lista == "parafusos" else [d[c] for c in campos]
            achadas = [peca(i) for i in ids]
            if ja_esta(d):
                continue
            if None in achadas or d["id"] in mudadas:
                ficam.add(d["nome"])
            else:
                saida[lista].append({**d, **({"pecas": achadas} if lista == "parafusos" else dict(zip(campos, achadas)))})
    manter = {d["id"] for lista in saida for d in dados.get(lista, ())}
    avisos = [f"Ficaram como estão no Tekla, porque eles ou uma das peças mudaram ou foram apagados lá: {', '.join(sorted(ficam)[:20])}."] if ficam else []
    return {**dados, **saida, "ligacoes": sorted(manter), "avisos": [*dados["avisos"], *avisos]}
