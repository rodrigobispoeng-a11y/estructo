"""Vistas de trabalho (MET.20c): planos em qualquer posição para lançar e conferir barras, como as vistas do CYPE 3D e o
plano de trabalho do SCIA Engineer. Sem Qt.

O plano tem origem, um eixo horizontal (u) e um eixo para cima (v). Pavimentos, eixos de locação e alinhamentos de pilares
dão vistas prontas, montadas do modelo a cada vez; as criadas por pontos ficam no edifício (`Edificio.vistas_trabalho`),
fora da assinatura do cálculo.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.modelo.elementos import _novo_id

Ponto3 = tuple[float, float, float]
PLANTA, EIXO, ALINHAMENTO, SALVA = "Pavimentos", "Eixos", "Alinhamentos de pilares", "Vistas criadas"
GRUPOS = (PLANTA, EIXO, ALINHAMENTO, SALVA)
TOL_DIRECAO = 1e-9
MESMO_ALINHAMENTO = 0.05         # m: pilares com o centro a até isto um do outro ficam no mesmo alinhamento


class PlanoInvalido(ValueError):
    pass


@dataclass
class VistaTrabalho:
    nome: str = ""
    origem: Ponto3 = (0.0, 0.0, 0.0)
    u: Ponto3 = (1.0, 0.0, 0.0)          # horizontal da vista, unitário
    v: Ponto3 = (0.0, 0.0, 1.0)          # vertical da vista, unitário e perpendicular a u
    grupo: str = SALVA
    id: str = field(default_factory=_novo_id)

    @property
    def normal(self) -> Ponto3:
        """Aponta para quem olha a vista."""
        return vetorial(self.u, self.v)

    @property
    def em_planta(self) -> bool:
        return abs(abs(self.normal[2]) - 1.0) < 1e-6

    @property
    def vertical(self) -> bool:
        return abs(self.normal[2]) < 1e-6

    def no_plano(self, p) -> tuple[float, float, float]:
        """(horizontal, vertical, distância ao plano) de um ponto do edifício."""
        d = [a - b for a, b in zip(p, self.origem)]
        return (escalar(d, self.u), escalar(d, self.v), escalar(d, self.normal))

    def no_espaco(self, x: float, y: float) -> Ponto3:
        return tuple(o + x * a + y * b for o, a, b in zip(self.origem, self.u, self.v))

    def mesmo_plano(self, outra: "VistaTrabalho") -> bool:
        """Se é o mesmo plano, visto do mesmo lado e com a mesma horizontal."""
        return min(escalar(self.u, outra.u), escalar(self.v, outra.v)) > 1 - 1e-9 and abs(self.no_plano(outra.origem)[2]) < 1e-4

    def paralela(self, distancia: float) -> "VistaTrabalho":
        """O mesmo plano, `distancia` m na direção de quem olha."""
        return replace(self, origem=tuple(o + distancia * n for o, n in zip(self.origem, self.normal)), grupo=SALVA,
                       id=_novo_id())


def escalar(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def vetorial(a, b) -> Ponto3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unitario(a) -> Ponto3:
    n = math.sqrt(escalar(a, a))
    if n < TOL_DIRECAO:
        raise PlanoInvalido("os pontos do plano coincidem")
    return tuple(c / n + 0.0 for c in a)


# --- criar ----------------------------------------------------------------------------------------------------------
def por_dois_pontos(a, b, nome: str = "", grupo: str = SALVA) -> VistaTrabalho:
    """O plano vertical que passa pelos dois pontos, com a horizontal da vista de `a` para `b`."""
    return VistaTrabalho(nome, tuple(map(float, a)), unitario((b[0] - a[0], b[1] - a[1], 0.0)), (0.0, 0.0, 1.0), grupo)


def por_tres_pontos(a, b, c, nome: str = "", grupo: str = SALVA) -> VistaTrabalho:
    """O plano dos três pontos (pórtico, fachada, água do telhado). A horizontal da vista é a reta de nível do plano, com
    o sentido de `a` para `b`, e a vertical aponta para cima; no plano horizontal, é a reta de `a` a `b`."""
    ab, ac = ([q - p for p, q in zip(a, x)] for x in (b, c))
    bruta = vetorial(ab, ac)
    if math.sqrt(escalar(bruta, bruta)) < 1e-6 * max(math.dist(a, b), math.dist(a, c), 1e-6):
        raise PlanoInvalido("os três pontos estão na mesma reta")
    n = unitario(bruta)
    if math.hypot(n[0], n[1]) < 1e-6:
        u = unitario((ab[0], ab[1], 0.0))
        return VistaTrabalho(nome, tuple(map(float, a)), u, (-u[1] + 0.0, u[0], 0.0), grupo)
    u = unitario((-n[1], n[0], 0.0))
    if escalar(u, ab) < -1e-9 or abs(escalar(u, ab)) <= 1e-9 and escalar(u, ac) < 0.0:
        u = tuple(-x + 0.0 for x in u)
    v = vetorial(n, u)
    if v[2] < 0.0:
        v = tuple(-x + 0.0 for x in v)
    return VistaTrabalho(nome, tuple(map(float, a)), u, v, grupo)


def pela_face(face: VistaTrabalho, nome: str = "", grupo: str = SALVA) -> VistaTrabalho:
    """AS.9z: o plano de trabalho no plano de uma face. A horizontal da vista é a reta de nível e a vertical aponta para cima, com a face de frente para
    quem olha; de pé, a vertical da vista é a cota; deitado, é a planta, vista de cima, com X e Y do edifício."""
    n = unitario(face.normal)
    if math.hypot(n[0], n[1]) < 1e-6:
        return VistaTrabalho(nome, face.origem, (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), grupo)
    u = unitario((-n[1], n[0], 0.0))
    origem = (*face.origem[:2], 0.0) if abs(n[2]) < 1e-6 else face.origem
    if abs(n[2]) < 1e-6:
        return VistaTrabalho(nome, origem, u, (0.0, 0.0, 1.0), grupo)
    return VistaTrabalho(nome, origem, u, unitario(vetorial(n, u)), grupo)


def do_pavimento(pavimento, cota: float | None = None, nome: str = "") -> VistaTrabalho:
    return VistaTrabalho(nome or pavimento.nome, (0.0, 0.0, float(pavimento.cota if cota is None else cota)),
                         (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), PLANTA, f"nivel:{pavimento.id}:{0 if cota is None else cota}")


# --- as prontas -----------------------------------------------------------------------------------------------------
def prontas(edificio) -> list[VistaTrabalho]:
    """Uma vista por ocorrência de pavimento (de baixo para cima), por eixo de locação e por alinhamento de pilares sem
    eixo, e depois as criadas."""
    saida = []
    for inst in edificio.instancias():
        pav = next(p for p in edificio.pavimentos if p.id == inst.pavimento_id)
        saida.append(replace(do_pavimento(pav, inst.cota, inst.nome), id=f"nivel:{pav.id}:{inst.indice}"))
    dos_eixos = []
    for eixo in edificio.eixos:
        if len(eixo.pontos) == 2 and math.dist(*eixo.pontos) > 1e-6:
            a, b = _da_esquerda(*eixo.pontos)
            dos_eixos.append(replace(por_dois_pontos((*a, 0.0), (*b, 0.0), f"Eixo {eixo.nome}", EIXO), id=f"eixo:{eixo.id}"))
    return [*saida, *dos_eixos, *_alinhamentos(edificio, dos_eixos), *edificio.vistas_trabalho]


def _da_esquerda(a, b):
    """A vista fica com quem olha de fora para dentro do desenho usual: X para a direita; no eixo vertical, Y."""
    return (a, b) if (b[0] - a[0], b[1] - a[1]) > (1e-6, 0.0) or abs(b[0] - a[0]) <= 1e-6 and b[1] > a[1] else (b, a)


def _alinhamentos(edificio, dos_eixos) -> list[VistaTrabalho]:
    from estructo.geometria.solidos import caixa_do_pilar
    from estructo.geometria import poligonos as pg
    centros = [(p, pg.centroide(caixa_do_pilar(p, p.lances[0]))) for p in edificio.pilares if p.lances]
    saida = []
    for k, direcao, letra in ((1, (1.0, 0.0), "Y"), (0, (0.0, 1.0), "X")):     # os paralelos a X têm o mesmo Y
        for grupo in _agrupar(centros, k):
            if len(grupo) < 2:
                continue
            valor = round(sum(c[k] for _p, c in grupo) / len(grupo), 6) + 0.0
            a = (0.0, valor, 0.0) if k else (valor, 0.0, 0.0)
            vista = por_dois_pontos(a, (a[0] + direcao[0], a[1] + direcao[1], 0.0),
                                    f"Pilares {_faixa(sorted((p.nome for p, _c in grupo), key=_ordem))}", ALINHAMENTO)
            if any(abs(escalar(v.normal, vista.normal)) > 1 - 1e-6 and abs(v.no_plano(a)[2]) <= MESMO_ALINHAMENTO
                   for v in dos_eixos):
                continue
            saida.append(replace(vista, id=f"pilares:{letra}:{valor:.3f}"))
    return saida


def _agrupar(centros, k: int) -> list[list]:
    saida: list[list] = []
    for item in sorted(centros, key=lambda c: c[1][k]):
        if saida and item[1][k] - saida[-1][0][1][k] <= MESMO_ALINHAMENTO:
            saida[-1].append(item)
        else:
            saida.append([item])
    return saida


def _faixa(nomes: list[str]) -> str:
    return ", ".join(nomes) if len(nomes) <= 4 else f"{nomes[0]} a {nomes[-1]}"


def _ordem(nome: str):
    import re
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", nome)]


def vizinha(vistas: list[VistaTrabalho], atual: VistaTrabalho, passo: int) -> VistaTrabalho | None:
    """A próxima vista pronta paralela à atual, do lado de quem olha (passo 1) ou para dentro (−1)."""
    paralelas = []
    for v in vistas:
        if abs(abs(escalar(v.normal, atual.normal)) - 1.0) < 1e-6:
            d = atual.no_plano(v.origem)[2] * passo
            if d > 1e-3:
                paralelas.append((d, GRUPOS.index(v.grupo), v))
    return min(paralelas, key=lambda x: x[:2])[2] if paralelas else None


# --- arquivo --------------------------------------------------------------------------------------------------------
def construir_vista(dados: dict, construir) -> VistaTrabalho:
    dados = {**dados, **{c: tuple(dados[c]) for c in ("origem", "u", "v") if isinstance(dados.get(c), list)}}
    return construir(VistaTrabalho, dados, "vista")


def validar_vistas_de_trabalho(vistas) -> list[str]:
    erros, vistos = [], set()
    for v in vistas:
        nome = v.nome.strip() if isinstance(v.nome, str) else ""
        if not nome:
            erros.append("Vista de trabalho sem nome.")
        elif nome.casefold() in vistos:
            erros.append(f"Duas vistas de trabalho com o nome {nome}.")
        vistos.add(nome.casefold())
        vetores = (v.origem, v.u, v.v)
        if not all(isinstance(p, tuple) and len(p) == 3 and all(isinstance(c, (int, float)) and math.isfinite(c) for c in p)
                   for p in vetores) or abs(escalar(v.u, v.u) - 1) > 1e-6 or abs(escalar(v.v, v.v) - 1) > 1e-6 \
                or abs(escalar(v.u, v.v)) > 1e-6:
            erros.append(f"{nome or 'Vista de trabalho'}: plano inválido.")
    return erros
