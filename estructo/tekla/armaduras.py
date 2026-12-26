"""As armaduras detalhadas do edifício como barras nativas do Tekla (TK.4, D-3216). Sem Qt.

As barras são as mesmas da vista 3D e do IFC (`bim.exportar_ifc.barras_do_edificio`). As iguais em fila (estribos, malhas) viram um grupo,
como quem detalha no Tekla faz; as demais vão uma a uma. Cada barra pertence à peça do elemento dela que está no mesmo lugar. Os pontos são os do
eixo da barra, em mm; a ponte confere no Tekla se o eixo ficou neles.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict

from estructo.colisao.barra3d import ACO_LISO
from estructo.colisao.painel_pi_3d import CANTONEIRA
from estructo.colisao.pilar_pre_3d import BAINHA
from estructo.desenho.barra import pino_minimo
from estructo.tekla.simular import leitura
from estructo.tekla.vinculo import chave_da_peca

COR = {5.0: "1", 6.3: "2", 8.0: "3", 10.0: "4", 12.5: "5", 16.0: "6", 20.0: "7", 25.0: "8", 32.0: "9"}
RETO = 0.5                # mm: até onde duas barras têm a mesma forma e estão na mesma fila
LONGE = 1000.0            # mm: a barra a mais que isto de todas as peças do elemento não é delas


def armaduras_do_edificio(edificio) -> tuple[list, list[str]]:
    """As barras dos detalhamentos já gerados, no lugar delas no edifício, e os avisos."""
    from estructo.bim.dxf_3d import nomes_dos_elementos
    from estructo.bim.exportar_ifc import barras_do_edificio
    from estructo.cena3d import Cena3D
    cena = Cena3D()
    cena.carregar(edificio)
    return barras_do_edificio(edificio, cena.exibidos.values(), nomes_dos_elementos(edificio))


def armaduras_para_tekla(barras, sem_catalogo: dict, catalogo: dict | None = None) -> tuple[list[dict], list[str]]:
    """[{"id": peça, "nome", "marca", "barras": [grupos]}] e os avisos. `sem_catalogo`: `edificio_para_tekla(edificio)`, de onde sai o lugar
    das peças."""
    pecas = defaultdict(list)
    for p in leitura(sem_catalogo)["pecas"]:
        pecas[chave_da_peca(p["id"])[0]].append(p)
    aco = _Aco(catalogo)
    filas, nomes, cordoalhas, perdidas = defaultdict(list), {}, 0, 0
    for b in barras:
        if b.uso == "cordoalha":
            cordoalhas += 1
            continue
        if b.uso in (BAINHA, CANTONEIRA):                # PRE.13d e PRE.23f: não são barras
            continue
        pontos = [tuple(round(c * 1000.0, 2) for c in q) for q in b.pontos]
        pontos = _limpos(_no_plano(pontos, b.bitola) if b.uso == "estribo" else pontos)
        peca = _peca_da_barra(pontos, pecas.get(b.elemento_id, ())) if len(pontos) > 1 and b.bitola > 0 else None
        tamanho = aco.nome(b.aco, b.bitola) if peca is not None else None
        if tamanho is None:
            perdidas += peca is None
            continue
        nomes[peca["id"]] = peca["nome"]
        filas[peca["id"], b.posicao, float(b.bitola), tamanho, _raio(b), _forma(pontos)].append(pontos)
    por_peca = defaultdict(list)
    for (ident, posicao, bitola, (classe, tamanho), raio, _f), lista in filas.items():
        for pontos, direcao, espacos in _em_filas(lista):
            por_peca[ident].append({"nome": posicao, "bitola": tamanho, "diametro": bitola, "aco": classe, "raio": raio,
                                    "cor": COR.get(round(bitola, 1), "10"), "pontos": [list(q) for q in pontos], "direcao": direcao, "espacos": espacos})
    avisos = []
    if cordoalhas:
        avisos.append(f"{cordoalhas} cordoalhas de protensão não foram ao Tekla.")
    if perdidas:
        avisos.append(f"{perdidas} barras não foram ao Tekla: a peça delas não está no envio.")
    if aco.faltam:
        avisos.append(f"O catálogo de barras do Tekla não tem: {', '.join(sorted(aco.faltam))}. Essas barras não foram.")
    return [{"id": i, "nome": nomes[i], "marca": _marca(grupos), "barras": grupos} for i, grupos in por_peca.items()], avisos


def nas_pecas_do_envio(armaduras: list[dict], dados: dict) -> tuple[list[dict], list[str]]:
    """As armaduras das peças que este envio (`casar`) grava ou reconhece no Tekla; a peça que mudou lá fica com as barras que tem."""
    enviadas, feitas_la = {p["id"] for p in dados["pecas"]}, dados.get("feitas_la") or {}
    vao = [a if a["id"] in enviadas else {**a, "guid": feitas_la[a["id"]]} for a in armaduras if a["id"] in enviadas or a["id"] in feitas_la]
    ficam = sorted({a["nome"] for a in armaduras if a["id"] not in enviadas and a["id"] not in feitas_la})
    if not ficam:
        return vao, []
    mais = f" e mais {len(ficam) - 20}" if len(ficam) > 20 else ""
    return vao, [f"As armaduras de {', '.join(ficam[:20])}{mais} não foram: a peça mudou ou foi apagada no Tekla."]


def quantas(armaduras: list[dict]) -> int:
    return sum(len(g["espacos"]) + 1 for a in armaduras for g in a["barras"])


def _marca(grupos) -> str:
    return hashlib.sha1(json.dumps(grupos, sort_keys=True).encode()).hexdigest()[:16]


class _Aco:
    """O nome da classe e da bitola no catálogo de barras do Tekla, que muda com o ambiente; sem o catálogo, os do Brasil."""

    def __init__(self, catalogo):
        self.itens = (catalogo or {}).get("barras") or []
        self.vistos: dict = {}
        self.faltam: set[str] = set()

    def nome(self, aco: str, bitola: float) -> tuple[str, str] | None:
        chave = (aco, bitola)
        if chave not in self.vistos:
            self.vistos[chave] = self._achar(*chave)
        return self.vistos[chave]

    def _achar(self, aco, bitola):
        if aco == ACO_LISO:                              # PRE.23d: a alça de içamento
            iguais = [q for q in self.itens if _numero(q["bitola"]) == round(bitola, 1) and ACO_LISO in q["aco"].upper()]
            if self.itens and not iguais:
                self.faltam.add(f"{ACO_LISO} Ø{bitola:g}")
                return None
            return (iguais[0]["aco"], iguais[0]["bitola"]) if iguais else (ACO_LISO, f"{bitola:g}")
        classe = "".join(c for c in aco if c.isdigit())[:2]
        if not self.itens:
            return f"CA-{classe}", f"{bitola:g}"
        iguais = [q for q in self.itens if _numero(q["bitola"]) == round(bitola, 1) and "CA" in q["aco"].upper()
                  and "".join(c for c in q["aco"] if c.isdigit())[:2] == classe]
        if not iguais:
            self.faltam.add(f"CA-{classe} Ø{bitola:g}")
            return None
        return iguais[0]["aco"], iguais[0]["bitola"]


def _numero(texto) -> float | None:
    try:
        return round(float(str(texto).upper().lstrip("ØD#").replace(",", ".")), 1)
    except ValueError:
        return None


def _raio(b) -> float:
    """Raio interno das dobras, mm: metade do pino do detalhe ou, sem ele, do mínimo da NBR 6118."""
    d = b.pino or pino_minimo(b.bitola, "60A" if b.aco.startswith("60") else "50A", "estribo" if b.fechada or b.uso == "estribo" else "longitudinal")
    return round((d or 0.0) / 2, 2)


def _no_plano(pontos: list, bitola: float) -> list:
    """O estribo do 3D anda uma bitola para o lado onde se fecha, para os ganchos não se cruzarem; no Tekla ele vai plano, como se detalha."""
    if len(pontos) < 4:
        return pontos
    n = [sum((a[i] - b[i]) * (a[j] + b[j]) for a, b in zip(pontos, [*pontos[1:], pontos[0]])) for i, j in ((1, 2), (2, 0), (0, 1))]
    c = math.hypot(*n)
    if c < 1.0:
        return pontos
    n = [v / c for v in n]
    cotas = [sum(p * q for p, q in zip(a, n)) for a in pontos]
    if max(cotas) - min(cotas) > 1.5 * bitola:
        return pontos
    eixo = max(range(3), key=lambda k: abs(n[k]))
    if abs(n[eixo]) > 0.99:                                               # o plano é o do desenho; a inclinação vem do próprio passo
        n = [float(k == eixo) for k in range(3)]
        cotas = [a[eixo] for a in pontos]
    plano = sorted(cotas)[len(cotas) // 2]
    return [tuple(round(a[k] - (h - plano) * n[k], 2) for k in range(3)) for a, h in zip(pontos, cotas)]


def _limpos(pontos: list) -> list:
    """Sem pontos repetidos nem no meio de um trecho reto."""
    saida: list = []
    for q in pontos:
        if saida and math.dist(q, saida[-1]) < RETO:
            continue
        if len(saida) > 1 and abs(math.dist(saida[-2], saida[-1]) + math.dist(saida[-1], q) - math.dist(saida[-2], q)) < 1e-3:
            saida.pop()
        saida.append(q)
    return saida


def _forma(pontos) -> tuple:
    a = pontos[0]
    return tuple(tuple(round((q[k] - a[k]) / RETO) for k in range(3)) for q in pontos)


def _peca_da_barra(pontos, pecas) -> dict | None:
    """A peça do elemento em que a barra está: a que tem mais dela dentro da caixa, ou a mais próxima."""
    if not pecas:
        return None
    amostra = [tuple(a[k] + (b[k] - a[k]) * t for k in range(3)) for a, b in zip(pontos, pontos[1:]) for t in (0.25, 0.75)]

    def fora(p):
        d = [math.dist(q, [min(max(q[k], p["minimo"][k]), p["maximo"][k]) for k in range(3)]) for q in amostra]
        return sum(v > 1.0 for v in d), sum(d) / len(d)
    peca = min(pecas, key=fora)
    return peca if fora(peca)[1] <= LONGE else None


def _em_filas(lista: list) -> list[tuple]:
    """[(pontos da primeira, direção, espaços)]: as barras de mesma forma, juntas quando estão numa reta. A barra só vai com espaços []."""
    livres = sorted(lista)
    saida = []
    while livres:
        a = livres.pop(0)
        melhor: tuple = ((0.0, 0.0, 0.0), [])
        direcoes = []
        for b in livres[:12]:                                             # as vizinhas dizem para onde a fila vai
            d = math.dist(a[0], b[0])
            if d < RETO:
                continue
            u = tuple((b[0][k] - a[0][k]) / d for k in range(3))
            if not any(abs(sum(p * q for p, q in zip(u, v))) > 0.99999 for v in direcoes) and _de_lado(a, u):
                direcoes.append(u)
        for u in direcoes:
            fila = []
            for b in livres:
                v = [b[0][k] - a[0][k] for k in range(3)]
                s = sum(p * q for p, q in zip(u, v))
                if abs(s) >= RETO and math.dist(v, [s * c for c in u]) < RETO:
                    fila.append((s, b))
            if len(fila) > len(melhor[1]):
                melhor = (u, fila)
        u, fila = melhor
        fila = sorted([(0.0, a), *fila], key=lambda q: q[0])
        usadas = {id(b) for _s, b in fila}
        livres = [b for b in livres if id(b) not in usadas]
        saida.append((fila[0][1], [round(c, 6) for c in u] if len(fila) > 1 else [], [round(t - s, 2) for (s, _), (t, _) in zip(fila, fila[1:])]))
    return saida


def _de_lado(pontos, u) -> bool:
    """A fila anda para fora do plano da barra dobrada, ou para o lado da reta: no Tekla o grupo não se distribui ao longo da barra."""
    trechos = [[(b[k] - a[k]) / math.dist(a, b) for k in range(3)] for a, b in zip(pontos, pontos[1:])]
    return all(abs(sum(p * q for p, q in zip(t, u))) < 0.02 for t in trechos)
