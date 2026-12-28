"""Edifício do Estructo → peças do Tekla Structures (TK.1), no formato de `ponte/PonteTekla.cs`. Sem Qt.

Cada lance de pilar, trecho de viga entre apoios e pano de laje vira uma peça nativa, com o concreto já recortado nos encontros
(pilar > viga > laje), para o volume do Tekla não contar duas vezes. O aço sai com o perfil do catálogo do Tekla. Todo pavimento
repetido é enviado. Medidas em mm.
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import replace
from functools import wraps

from estructo.geometria import poligonos as pg
from estructo.geometria.solidos import SolidoMalha
from estructo.tekla import ligacoes
from estructo.tekla import perfis as tp
from estructo.tekla.marca import marca

FORMATO, VERSAO = "estructo-tekla", 1
COR = {"Pilar": "4", "Viga": "3", "Laje": "2", "Barra": "7"}             # classes (cores) do Tekla
COR_FUNDACAO, COR_ACO = "6", "7"
NOME = {"Bloco": "BLOCO", "Sapata": "SAPATA", "Estaca": "ESTACA", "Muro": "MURO", "Parede": "PAREDE", "Cortina": "CORTINA",
        "VigaAlavanca": "VIGA ALAVANCA", "Tubulao": "TUBULAO", "Tubulão": "TUBULÃO", "Escada": "ESCADA", "Consolo": "CONSOLO"}
FUNDACOES = ("Bloco", "Sapata", "Estaca", "VigaAlavanca", "Tubulao", "Tubulão", "Enchimento do cálice")
SEM_O_NOME_DO_DONO = {"Estaca": "ESTACA", "Enchimento do cálice": "ENCHIMENTO"}
FORA = ("Cubeta", "Enchimento", "EPS", "Vigota")                         # vazios e enchimentos: a peça já sai com o furo
FURO = "FURO ESTRUCTO"                                                    # o nome que a ponte reconhece ao atualizar
FOLGA = 0.02                                                             # m: o corte passa das faces da peça
FIO = 0.0005                                                             # m
AREA_MINIMA = 1e-4                                                       # m²
LIMITE_ID = 79                                                           # caracteres de uma propriedade do usuário no Tekla


def _mm(v: float) -> float:
    return round(v * 1000.0, 3) + 0.0


def _p3(x, y, z) -> list[float]:
    return [_mm(x), _mm(y), _mm(z)]


def _medida(v: float) -> str:
    return f"{round(v * 1000.0, 1):g}"


def _placa(contorno, z0: float, z1: float, **dados) -> dict:
    z = (z0 + z1) / 2
    return {"classe": "ContourPlate", "perfil": _medida(z1 - z0), "contorno": [_p3(x, y, z) for x, y in contorno], **dados}


def _cortes(poligonos, z0: float, z1: float, material: str) -> list[dict]:
    return [_placa(c, z0 - FOLGA, z1 + FOLGA, nome=FURO, material=material) for c in poligonos if pg.area(c) > AREA_MINIMA]


def _circulo(contorno) -> tuple[tuple[float, float], float] | None:
    """(centro, diâmetro) do polígono regular de muitos lados."""
    if len(contorno) < 20:
        return None
    c = pg.centroide(contorno)
    raios = [math.dist(c, q) for q in contorno]
    # o diâmetro pela área: o polígono da estaca é o de mesma área do círculo (D-81)
    return (c, round(2 * math.sqrt(pg.area(contorno) / math.pi), 3)) if max(raios) - min(raios) < 0.005 * max(raios) else None


def _caixa_girada(contorno, u) -> tuple[float, float, float, float]:
    """(s0, s1, n0, n1) na direção u e na normal à esquerda dela."""
    s = [x * u[0] + y * u[1] for x, y in contorno]
    n = [-x * u[1] + y * u[0] for x, y in contorno]
    return min(s), max(s), min(n), max(n)


def _de_volta(u, s: float, n: float) -> tuple[float, float]:
    return s * u[0] - n * u[1], s * u[1] + n * u[0]


def _retangulo(u, s0, s1, n0, n1):
    return [_de_volta(u, *q) for q in ((s0, n0), (s1, n0), (s1, n1), (s0, n1))]


def altura_no_tekla(forma: str, altura, largura) -> list[float]:
    """Para onde aponta a altura da seção no Tekla. As posições de repouso diferem: o U do Tekla abre para o outro lado, e o canto
    da cantoneira fica do outro lado da alma (medido no Tekla 2025, pelo centro de gravidade das peças)."""
    v = largura if forma == "L" else altura
    s = -1.0 if forma in ("U", "Ue") else 1.0
    return [round(s * c, 9) + 0.0 for c in v]


def _aco(nome_do_perfil: str, inicio, fim, altura, largura, catalogo, criterios) -> dict:
    from estructo.modelo.perfis_metalicos import perfil
    return {"perfil": tp.nome_no_tekla(nome_do_perfil, catalogo), "material": tp.aco_no_tekla(_aco_do_perfil(nome_do_perfil, criterios), catalogo),
            "cor": COR_ACO, "inicio": _p3(*inicio), "fim": _p3(*fim), "altura": altura_no_tekla(perfil(nome_do_perfil).forma, altura, largura)}


def _aco_do_perfil(nome: str, criterios) -> str:
    from estructo.aco.verificacao_edificio import CRITERIO_DO_ACO
    from estructo.criterios.catalogo.metalicas import CRITERIOS
    from estructo.modelo.perfis_metalicos import perfil
    ident = CRITERIO_DO_ACO[perfil(nome).familia]
    if criterios is not None:
        return str(criterios(ident))
    return next(str(c.padrao) for c in CRITERIOS if c.chave == ident)


class _Envio:
    FURO = FURO

    def __init__(self, edificio, catalogo, criterios):
        self.e, self.catalogo, self.criterios = edificio, catalogo, criterios
        self.pecas: list[dict] = []
        self.fora: dict[str, int] = {}
        self.quase_retas: list[str] = []                                 # curvas que o Tekla desenha retas (D-3732)
        self.curvas_inteiras: list[str] = []                             # curvas que foram sem algum corte das ligações (D-3732)
        self.compostos: dict[str, str] = {}                              # id → nome das peças de perfil composto, que o Tekla não tem
        self.inteiras: dict[str, int] = {}                               # foram sem o recorte do encontro
        self.avisos: list[str] = []
        self.niveis = {(i.pavimento_id, i.indice): f"{i.nome}|{round(i.cota, 4):g}" for i in edificio.instancias()}
        self.fck_pav = {p.id: p.fck or edificio.fck for p in edificio.pavimentos}
        self.fck_pil = {p.id: p.fck_pilares or edificio.fck_pilares for p in edificio.pavimentos}
        self.elementos = {x.id: x for x in edificio.pilares}
        for pav in edificio.pavimentos:
            for lista in ("vigas", "lajes", "blocos", "sapatas", "muros", "paredes", "cortinas", "tubuloes", "vigas_alavanca", "escadas",
                          "consolos"):
                self.elementos.update((x.id, x) for x in getattr(pav, lista, None) or ())

    def concreto(self, p) -> str:
        fck = getattr(self.elementos.get(p.elemento_id), "fck", None) or (
            self.e.fck_fundacoes if p.tipo in FUNDACOES else self.fck_pil[p.pavimento_id] if p.tipo == "Pilar" else self.fck_pav[p.pavimento_id])
        return tp.concreto_no_tekla(float(fck), self.catalogo)

    def por(self, p, ident: str, tipo: str, dados: dict) -> None:
        obj = self.elementos.get(p.elemento_id)
        nome = getattr(obj, "nome", "") or getattr(p, "nome", "") or NOME.get(p.tipo, p.tipo.upper())
        self.pecas.append({"id": _identificacao(ident), "tipo": tipo, "nome": SEM_O_NOME_DO_DONO.get(p.tipo, nome),
                           "pavimento": self.niveis.get((p.pavimento_id, p.ocorrencia), ""),
                           "cor": COR_FUNDACAO if p.tipo in FUNDACOES else COR.get(p.tipo, "1"), **dados})

    # --- concreto ---------------------------------------------------------------------------------------------------
    def pilar(self, p) -> None:
        pilar = self.elementos[p.elemento_id]
        circulo = _circulo(p.contorno)
        dados = {"classe": "Pilar", "material": self.concreto(p)}
        if circulo and not p.furos:
            (x, y), d = circulo
            dados.update(perfil=f"D{_medida(d)}", inicio=_p3(x, y, p.z0), fim=_p3(x, y, p.z1))
        elif pilar.forma == "Retangular" and not p.furos:
            u = (math.cos(pilar.angulo), math.sin(pilar.angulo))
            s0, s1, n0, n1 = _caixa_girada(p.contorno, u)
            x, y = _de_volta(u, (s0 + s1) / 2, (n0 + n1) / 2)
            dados.update(perfil=f"{_medida(n1 - n0)}*{_medida(s1 - s0)}", inicio=_p3(x, y, p.z0), fim=_p3(x, y, p.z1),
                         altura=[-u[1], u[0], 0.0])
        else:
            return self.prisma(p, "Pilar")
        self.por(p, p.id, "Pilar", dados)

    def composto(self, x, perfil: str) -> bool:
        """AS.4a: a dupla cantoneira, os caixões e o I de altura variável (AS.4b) não têm aqui o perfil do Tekla. Ficam fora, com aviso."""
        p = tp.pm.perfil(perfil)
        if p.alturas or p.forma.startswith("2"):
            self.compostos[x.id] = x.nome
            return True
        return False

    def pilar_de_aco(self, p) -> None:
        pilar = self.elementos[p.elemento_id]
        if self.composto(pilar, p.perfil):
            return
        u = (math.cos(pilar.angulo), math.sin(pilar.angulo))
        s0, s1, n0, n1 = _caixa_girada(p.contorno, u)
        x, y = _de_volta(u, (s0 + s1) / 2, (n0 + n1) / 2)
        self.por(p, p.id, "Pilar", {"classe": "Pilar", **_aco(p.perfil, (x, y, p.z0), (x, y, p.z1), (-u[1], u[0], 0.0), (*u, 0.0),
                                                            self.catalogo, self.criterios)})

    def viga(self, p, inteira, tipo: str = "Viga") -> None:
        """O trecho entre apoios: barra de seção b × h no eixo, com o que os encontros tiram da ponta como corte."""
        q = inteira.contorno
        lados = [(math.dist(a, b), a, b) for a, b in zip(q, (*q[1:], q[0]))]
        u = self._direcao(p, lados)
        _s0, _s1, n0, n1 = _caixa_girada(q, u)
        if n1 - n0 <= pg.TOL:
            return
        s0, s1, a0, a1 = _caixa_girada(p.contorno, u)
        material = self.concreto(p)
        from estructo.geometria.solidos import _uniao_menos
        restos = [c for c, _f in _uniao_menos(_retangulo(u, s0, s1, n0, n1), (), [p.contorno])]
        n = (n0 + n1) / 2
        z = (p.z0 + p.z1) / 2
        ini, fim = _de_volta(u, s0, n), _de_volta(u, s1, n)
        self.por(p, p.id, tipo, {"classe": "Viga", "perfil": f"{_medida(p.z1 - p.z0)}*{_medida(n1 - n0)}", "material": material,
                                   "inicio": _p3(*ini, z), "fim": _p3(*fim, z), "altura": [0.0, 0.0, 1.0],
                                   "meia_altura": _pelo_topo(p.z1 - p.z0),
                                   "cortes": _cortes([*restos, *p.furos], p.z0, p.z1, material)})

    def _direcao(self, p, lados) -> tuple[float, float]:
        """A direção do trecho no eixo da viga (o maior lado que a acompanha), no sentido do lançamento."""
        viga = self.elementos.get(p.elemento_id)
        pts = [tuple(q) for q in getattr(viga, "pontos", ())]
        trechos = [(a, b) for a, b in zip(pts, pts[1:]) if math.dist(a, b) > pg.TOL]
        try:
            a, b = trechos[int(p.id.split(":")[3].split("~")[0]) - 1]
        except (IndexError, ValueError):
            _c, a, b = max(lados)
        c = math.dist(a, b)
        return (b[0] - a[0]) / c, (b[1] - a[1]) / c

    def prisma(self, p, tipo: str = "") -> None:
        material = self.concreto(p)
        circulo = _circulo(p.contorno)
        if circulo and not p.furos:
            (x, y), d = circulo
            dados = {"classe": "Pilar", "perfil": f"D{_medida(d)}", "material": material, "inicio": _p3(x, y, p.z0), "fim": _p3(x, y, p.z1)}
        else:
            dados = _placa(p.contorno, p.z0, p.z1, material=material, cortes=_cortes(p.furos, p.z0, p.z1, material))
            if p.tipo == "Laje":
                dados["meia_altura"] = _pelo_topo(p.z1 - p.z0)
        self.por(p, p.id, tipo or p.tipo, dados)

    def em_faixas(self, p) -> None:
        """PRE.14b: a fundação com cálice e o enchimento dele, em placas com o furo. Na sapata chanfrada o maciço vai como reta."""
        if getattr(p, "chanfrada", False):
            self.avisos.append(f"{self.elementos[p.elemento_id].nome}: sapata chanfrada com cálice, enviada como sapata reta.")
        for q in p.faixas:
            self.prisma(q)

    def malha(self, p, inteira) -> None:
        """TK.3: sapata chanfrada, lance de escada, muro, tubulão e consolo, como placas cortadas por planos. O que tem outra forma fica fora."""
        if p.tipo == "Pilar" and self.pilar_inclinado(inteira):
            return
        if getattr(self.elementos.get(p.elemento_id), "tipo", "") == "Helicoidal":
            if p is not inteira:
                self.inteiras[p.tipo] = self.inteiras.get(p.tipo, 0) + 1
            return self.helicoidal(inteira)
        if p.tipo == "VigaAlavanca":                                     # recortada na sapata chanfrada: vai inteira, por dentro dela
            return self.viga(inteira, inteira, "VigaAlavanca")
        enviado, placas = p, self._placas(p)
        if not placas and p is not inteira:
            enviado, placas = inteira, self._placas(inteira)
            if placas:
                self.inteiras[p.tipo] = self.inteiras.get(p.tipo, 0) + 1
        if not placas:
            self.fora[p.tipo] = self.fora.get(p.tipo, 0) + 1
            return
        material = self.concreto(p)
        for k, q in enumerate(placas, start=1):
            plana = abs(q.normal[2]) > 1 - 1e-8 and not q.planos and not q.furos
            circulo = _circulo([c[:2] for c in q.contorno]) if plana else None
            if circulo:
                (x, y), d = circulo
                if p.tipo == "Tubulão":                                   # o polígono da malha dele é inscrito no círculo
                    d = round(2 * max(math.dist((x, y), c[:2]) for c in q.contorno), 3)
                z = q.contorno[0][2]
                dados = {"classe": "Pilar", "perfil": f"D{_medida(d)}", "material": material, "inicio": _p3(x, y, z - q.espessura / 2),
                         "fim": _p3(x, y, z + q.espessura / 2)}
            else:
                dados = self._da_placa(q, material)
            if len(placas) == 1:
                dados["volume"] = round(enviado.volume * 1e9)
            self.por(p, p.id if len(placas) == 1 else f"{p.id}~{k}", p.tipo, dados)

    def pilar_inclinado(self, p) -> bool:
        """TK.3c: o lance como pilar nativo na reta do eixo, com a seção transversal, passando dos dois níveis e cortado neles. Falso na forma que
        não se inclina (D-576)."""
        from estructo.modelo import pavimento_tipo as pt
        pilar = pt.ler(self.elementos[p.elemento_id], p.pavimento_id, p.ocorrencia)
        lance = pilar.lance(p.pavimento_id)
        if lance.perfil and self.composto(pilar, lance.perfil):
            return True
        if not lance.perfil and pilar.forma not in ("Retangular", "Circular"):
            return False
        n = len(p.vertices) // 2                                         # os cortes de baixo e de cima, com os mesmos vértices
        a, b = ((*pg.centroide([v[:2] for v in q]), q[0][2]) for q in (p.vertices[:n], p.vertices[n:]))
        if lance.perfil:                                                 # no perfil sem dupla simetria, o eixo é o do meio da caixa
            a, b = (self._meio_da_caixa(pilar, lance, self._corte(p, pilar, k)) + (q[2],) for k, q in enumerate((a, b)))
        c = math.dist(a, b)
        x = tuple((q - r) / c for q, r in zip(b, a))
        d = math.hypot(x[0], x[1])
        if d < 1e-9:
            u, tomba = (1.0, 0.0), (1.0, 0.0, 0.0)
        else:
            u = (x[0] / d, x[1] / d)
            tomba = (u[0] * x[2], u[1] * x[2], -d)                       # a direção da inclinação, no plano da seção

        def na_secao(v):
            s, t = v[0] * u[0] + v[1] * u[1], -v[0] * u[1] + v[1] * u[0]
            return (s * tomba[0] - t * u[1], s * tomba[1] + t * u[0], s * tomba[2])
        largura, altura = (math.cos(pilar.angulo), math.sin(pilar.angulo)), (-math.sin(pilar.angulo), math.cos(pilar.angulo))
        h = lance.b if pilar.forma == "Circular" and not lance.perfil else lance.h
        meia = sum(m / 2 * abs(v[0] * u[0] + v[1] * u[1]) for m, v in ((lance.b, largura), (h, altura)))
        passa = meia * d / x[2] + FOLGA
        ini, fim = (tuple(q + s * passa * r for q, r in zip(z, x)) for z, s in ((a, -1), (b, 1)))
        if lance.perfil:
            dados = _aco(lance.perfil, ini, fim, na_secao(altura), na_secao(largura), self.catalogo, self.criterios)
        else:
            dados = {"material": self.concreto(p), "inicio": _p3(*ini), "fim": _p3(*fim),
                     "perfil": f"D{_medida(lance.b)}" if pilar.forma == "Circular" else f"{_medida(lance.h)}*{_medida(lance.b)}"}
            if pilar.forma != "Circular":
                dados["altura"] = [round(q, 9) + 0.0 for q in na_secao(altura)]
        self.por(p, p.id, "Pilar", {"classe": "Pilar", **dados, "volume": round(p.volume * 1e9),
                                    "planos": [[_p3(*a), [0.0, 0.0, -1.0]], [_p3(*b), [0.0, 0.0, 1.0]]]})
        return True

    @staticmethod
    def _corte(p, pilar, k: int):
        n = len(p.vertices) // 2
        return [v[:2] for v in p.vertices[k * n:(k + 1) * n]]

    @staticmethod
    def _meio_da_caixa(pilar, lance, corte) -> tuple[float, float]:
        """O meio da caixa do perfil no corte horizontal: os lados da caixa continuam paralelos depois de esticada."""
        from estructo.modelo.pilar_inclinado import esticar
        e = pilar.estiramento
        volta = esticar(corte, corte[0], (1.0 / e[0], e[1], e[2])) if e else corte
        w = (math.cos(pilar.angulo), math.sin(pilar.angulo))
        s0, s1, n0, n1 = _caixa_girada(volta, w)
        meio = _de_volta(w, (s0 + s1) / 2, (n0 + n1) / 2)
        return tuple(esticar([meio], corte[0], e)[0]) if e else meio

    def helicoidal(self, p) -> None:
        """TK.3c: uma placa por fatia de degrau; no Tekla elas ficam numa unidade só (`conjunto`)."""
        from estructo.modelo import pavimento_tipo as pt
        from estructo.tekla import helicoidal
        r = pt.ler(self.elementos[p.elemento_id], p.pavimento_id, p.ocorrencia)
        cota = next(i.cota for i in self.e.instancias_de(p.pavimento_id) if i.indice == p.ocorrencia)
        material = self.concreto(p)
        placas = helicoidal.placas(r, cota - float(r.desnivel_inicio))
        ids = [helicoidal.identificacao(p.id, k, len(placas)) for k in range(1, len(placas) + 1)]
        for ident, (q, volume) in zip(ids, placas):
            self.por(p, ident, helicoidal.TIPO, {**self._da_placa(q, material), "volume": round(volume * 1e9), "conjunto": _identificacao(ids[0])})

    @staticmethod
    def _da_placa(q, material: str) -> dict:
        return {"classe": "ContourPlate", "perfil": _medida(q.espessura), "contorno": [_p3(*c) for c in q.contorno], "material": material,
                "cortes": [{"classe": "ContourPlate", "nome": FURO, "material": material, "perfil": _medida(q.espessura + 2 * FOLGA),
                            "contorno": [_p3(*c) for c in f]} for f in q.furos],
                "planos": [[_p3(*o), [round(c, 9) + 0.0 for c in n]] for o, n in q.planos]}

    def _placas(self, p) -> list:
        from estructo.modelo import tubuloes
        from estructo.modelo.muros import contorno_secao
        from estructo.tekla import malhas
        if not isinstance(p, SolidoMalha):
            return []
        partes = [(p.vertices, p.triangulos)]
        if p.tipo == "Muro":
            partes = malhas.aneis(p.vertices, p.triangulos, len(contorno_secao(self.elementos[p.elemento_id])))
        elif p.tipo == "Tubulão":
            partes = malhas.aneis(p.vertices, p.triangulos, tubuloes.LADOS_MALHA)
        saida = []
        for vertices, triangulos in partes:
            placas = malhas.como_placa(vertices, triangulos, deitada=p.tipo in FUNDACOES)
            if not placas:
                return []
            saida += placas
        return saida

    def rampa(self, p) -> None:
        a, b, _c = p.plano
        material = self.concreto(p)
        meio = [_p3(x, y, sum(p.cotas_em(x, y)) / 2) for x, y in p.contorno]
        self.por(p, p.id, "Laje", {"classe": "ContourPlate", "perfil": _medida(p.vertical / math.sqrt(1 + a * a + b * b)), "contorno": meio,
                                   "material": material, "cortes": _cortes(p.furos, p.z0, p.z1, material)})

    # --- aço --------------------------------------------------------------------------------------------------------
    def vigas_de_aco(self) -> None:
        from estructo.geometria.solidos_metalicos import das_vigas
        for ident, barras in das_vigas(self.e).items():
            viga = self.elementos[ident]
            if self.composto(viga, viga.perfil):
                continue
            pts = [tuple(map(float, q)) for q in viga.pontos]
            retos = [(a, b) for a, b in zip(pts, pts[1:]) if math.dist(a, b) > pg.TOL]
            for p in barras:
                xs = [v[0] for v in p.vertices]
                ys = [v[1] for v in p.vertices]
                centro = (sum(xs) / len(xs), sum(ys) / len(ys))
                a, b = min(retos, key=lambda r: _distancia(centro, *r))
                c = math.dist(a, b)
                u = ((b[0] - a[0]) / c, (b[1] - a[1]) / c)
                s0, s1, n0, n1 = _caixa_girada([v[:2] for v in p.vertices], u)
                # a altura no meio da seção em cada ponta: a do contorno do perfil, sem a mesa recortada
                nivel = self._nivel(p, viga)
                total, inicio = sum(math.dist(*r) for r in retos), sum(math.dist(*r) for r in retos[:retos.index((a, b))])
                queda = 0.0 if viga.dfs_fim is None else viga.dfs_fim - viga.dfs
                base = a[0] * u[0] + a[1] * u[1]

                def cota(s):
                    return nivel - viga.dfs - queda * (inicio + s - base) / total - viga.h / 2
                n = (n0 + n1) / 2
                ini, fim = (*_de_volta(u, s0, n), cota(s0)), (*_de_volta(u, s1, n), cota(s1))
                from estructo.modelo.barras_metalicas import eixos_locais
                from estructo.modelo import perfis_metalicos as pm
                _x, largura, altura = eixos_locais(ini, fim)
                # a cantoneira vai pela linha do meio: o Y dela no Tekla corre na largura, e lá o lançamento pela de cima a tira do lugar
                pelo_topo = abs(ini[2] - fim[2]) < 1e-6 and pm.perfil(viga.perfil).forma != "L"
                self.por(p, p.id, "Viga", {"classe": "Viga", **_aco(viga.perfil, ini, fim, altura, largura, self.catalogo, self.criterios),
                                           **({"meia_altura": _pelo_topo(viga.h)} if pelo_topo else {})})

    def _nivel(self, p, viga) -> float:
        from estructo.geometria.solidos import _desnivel_auxiliar
        cota = next(i.cota for i in self.e.instancias_de(p.pavimento_id) if i.indice == p.ocorrencia)
        return cota - _desnivel_auxiliar(self.e, p.pavimento_id, viga)

    def barras(self) -> None:
        from estructo.geometria.solidos_metalicos import trechos_da_barra
        from estructo.modelo import barras_metalicas as bm
        from estructo.modelo.ligacoes_modelo import dos_perfis
        from estructo.modelo.perfis_metalicos import catalogo
        from estructo.tekla import curvas
        ligadas, cat = dos_perfis(self.e), catalogo()
        for b in self.e.barras_metalicas:
            if self.composto(b, b.perfil):
                continue
            pav, diagonal = bm.pavimento_da_barra(self.e, b), math.hypot(cat[b.perfil].b, cat[b.perfil].h) / 1000.0
            if b.flecha:                                 # AS.4m, e AS.4u: com os cortes das ligações nas pontas
                x = ligadas.get(b.id)
                cortada = curvas.cortada(b, x)
                if cortada is None or x is not None and x.recortes:
                    self.curvas_inteiras.append(b.nome)
                arco, planos = cortada or (bm.arco_montado(b), ())
                a, z = arco.ponto(arco.a0), arco.ponto(arco.a1)
                _x, largura, altura = bm.eixos_locais(b.inicio, b.fim, b.angulo)
                self.pecas.append({"id": f"{b.id}:{pav}:1", "tipo": f"Barra:{b.funcao}", "nome": b.nome, "classe": "Viga",
                                   "pavimento": self.niveis.get((pav, 1), ""), **_aco(b.perfil, a, z, altura, largura, self.catalogo, self.criterios),
                                   **({"planos": [[_p3(*p), [round(c, 9) + 0.0 for c in n]] for p, n in planos]} if planos else {}),
                                   **({} if curvas.vai_reta(arco) else curvas.para_o_tekla(b, arco))})
                if curvas.reta_no_tekla(arco):
                    self.quase_retas.append(b.nome)
                continue
            for k, t in enumerate(trechos_da_barra(b, ligadas.get(b.id)), start=1):      # TK.5: sem o que as ligações cortam
                x, largura, altura = bm.eixos_locais(t.a, t.b, b.angulo)
                pontas, planos = [t.a, t.b], []
                for i, (p, n, fora) in enumerate(((t.a, t.na, -1.0), (t.b, t.nb, 1.0))):
                    cos = sum(q * r for q, r in zip(n, x))
                    if cos < 0.99999:                                    # a ponta esquadrejada: a barra passa do plano, e ele a corta
                        sobra = fora * (diagonal / 2 * math.sqrt(max(0.0, 1 - cos * cos)) / cos + FOLGA)
                        pontas[i] = tuple(q + sobra * r for q, r in zip(p, x))
                        planos.append([_p3(*p), [round(fora * q, 9) + 0.0 for q in n]])
                self.pecas.append({"id": f"{b.id}:{pav}:1" + (f":{k}" if k > 1 else ""), "tipo": f"Barra:{b.funcao}", "nome": b.nome, "classe": "Viga",
                                   "pavimento": self.niveis.get((pav, 1), ""), **({"planos": planos} if planos else {}),
                                   **_aco(b.perfil, *pontas, altura, largura, self.catalogo, self.criterios)})


def _distancia(q, a, b) -> float:
    c2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
    t = max(0.0, min(1.0, ((q[0] - a[0]) * (b[0] - a[0]) + (q[1] - a[1]) * (b[1] - a[1])) / c2))
    return math.dist(q, (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))


def _soltos(p) -> list:
    """O recorte deixa ligados por uma linha sem largura os trechos de uma viga com a largura exata do pilar: aqui eles se soltam."""
    from shapely.geometry import Polygon
    aberto = Polygon(p.contorno, p.furos).buffer(0).buffer(-FIO, join_style="mitre").buffer(FIO, join_style="mitre")
    partes = sorted((q for q in getattr(aberto, "geoms", [aberto]) if q.area > AREA_MINIMA), key=lambda q: q.bounds)
    if len(partes) < 2:
        return [p]
    return [replace(p, id=f"{p.id}{'-' if '~' in p.id else '~'}{k}", contorno=tuple(q.exterior.coords)[:-1],
                    furos=tuple(tuple(f.coords)[:-1] for f in q.interiors), emendas=frozenset()) for k, q in enumerate(partes, start=1)]


def _lendo_uma_vez(funcao):
    """MT.2d: as peças de aço, as ligações e os furos lidos uma vez para o envio inteiro."""
    @wraps(funcao)
    def com_as_pecas_lidas(edificio, *args, **kwargs):
        from estructo.geometria.pecas_de_aco import lendo
        with lendo(edificio):
            return funcao(edificio, *args, **kwargs)
    return com_as_pecas_lidas


@_lendo_uma_vez
def edificio_para_tekla(edificio, catalogo: dict | None = None, criterios=None) -> dict:
    """`catalogo`: o do Tekla do usuário (`PonteTekla catalogo`), para os nomes de perfis e materiais."""
    from estructo.geometria.encontros import recortar_encontros
    from estructo.geometria.solidos import PilarDeAco, RampaNaVista, solidos_do_edificio
    from estructo.geometria.solidos_calice import ENCHIMENTO, EmFaixas
    envio = _Envio(edificio, catalogo, criterios)
    de_aco = {v.id for pav in edificio.pavimentos for v in pav.vigas if v.perfil}
    fora = {b.id for lista in (edificio.barras_metalicas, edificio.chapas_metalicas, edificio.parafusos_metalicos) for b in lista}
    todos = [p for i, lista in solidos_do_edificio(edificio).items() if i not in de_aco and i not in fora for p in lista
             if not p.tipo.startswith(FORA) or p.tipo == ENCHIMENTO]
    inteiras = {p.id: p for p in todos}
    for pedacos in recortar_encontros(todos).values():
        for p in pedacos:
            if isinstance(p, RampaNaVista):
                envio.rampa(p)
            elif isinstance(p, EmFaixas):
                envio.em_faixas(p)
            elif isinstance(p, SolidoMalha):
                envio.malha(p, inteiras.get(p.id.split("~")[0], p))
            elif isinstance(p, PilarDeAco):
                envio.pilar_de_aco(p)
            elif p.tipo == "Pilar":
                envio.pilar(p)
            elif p.tipo == "VigaAlavanca":
                envio.viga(inteiras[p.id.split("~")[0]], inteiras[p.id.split("~")[0]], "VigaAlavanca")
            elif p.tipo == "Viga":
                for q in _soltos(p):
                    envio.viga(q, inteiras.get(p.id.split("~")[0], p))
            else:
                envio.prisma(p)
    envio.vigas_de_aco()
    envio.barras()
    ligacoes.recortes(envio)
    ligacoes.chapas(envio)
    ligacoes.chumbadores(envio)
    prendem = {"parafusos": ligacoes.parafusos(envio), "soldas": ligacoes.soldas(envio)}
    if envio.fora:
        envio.avisos.append("Não foram ao Tekla (a forma não se faz com placas): "
                            + ", ".join(f"{t} ({n})" for t, n in sorted(envio.fora.items())) + ".")
    if envio.compostos:
        nomes = sorted(set(envio.compostos.values()))
        envio.avisos.append("Não foram ao Tekla (perfil composto ou de altura variável, sem equivalente no envio): " + ", ".join(nomes[:12])
                            + (f" e mais {len(nomes) - 12}" if len(nomes) > 12 else "") + ".")
    if envio.quase_retas:
        nomes = sorted(envio.quase_retas)
        envio.avisos.append("A curva é tão aberta que o Tekla pode desenhar o perfil reto: " + ", ".join(nomes[:12])
                            + (f" e mais {len(nomes) - 12}" if len(nomes) > 12 else "") + ".")
    if envio.curvas_inteiras:
        nomes = sorted(envio.curvas_inteiras)
        envio.avisos.append("Os perfis curvos foram sem todos os cortes das ligações nas pontas; confira-os no Tekla: " + ", ".join(nomes[:12])
                            + (f" e mais {len(nomes) - 12}" if len(nomes) > 12 else "") + ".")
    if envio.inteiras:
        envio.avisos.append("Foram inteiras, sem o recorte do encontro com outras peças: "
                            + ", ".join(f"{t} ({n})" for t, n in sorted(envio.inteiras.items())) + ".")
    for p in envio.pecas:
        p["base"] = marca(p)
    return {"formato": FORMATO, "versao": VERSAO, "pecas": envio.pecas, "malha": _malha(edificio), "avisos": envio.avisos, **prendem}


def _identificacao(ident: str) -> str:
    """O id cabe na propriedade do Tekla: quando passa, o pavimento vai encurtado; elemento, ocorrência e parte ficam."""
    if len(ident) <= LIMITE_ID:
        return ident
    elemento, pavimento, resto = ident.split(":", 2)
    return f"{elemento}:{hashlib.sha1(pavimento.encode()).hexdigest()[:12]}:{resto}"[:LIMITE_ID]


def _pelo_topo(altura: float) -> float:
    """Meia altura, em mm. A viga e a laje deitadas são lançadas no Tekla pela linha de cima, como se faz nele: trocada a seção lá, o
    topo não sai do nível."""
    return round(altura * 500.0, 3)


def _malha(edificio) -> dict:
    """Os eixos ortogonais do edifício e os níveis. No Tekla, X e Y são passos a partir do primeiro; Z são cotas."""
    xs, ys = {}, {}
    for eixo in edificio.eixos:
        if len(eixo.pontos) < 2:
            continue
        a, b = eixo.pontos[0], eixo.pontos[-1]
        if abs(a[0] - b[0]) <= 1e-3 < abs(a[1] - b[1]):
            xs.setdefault(_mm(a[0]), eixo.nome)
        elif abs(a[1] - b[1]) <= 1e-3 < abs(a[0] - b[0]):
            ys.setdefault(_mm(a[1]), eixo.nome)
    if not xs or not ys:                                     # sem eixos: os limites dos pilares e vigas, sem nome
        pontos = [(p.x, p.y) for p in edificio.pilares] + [tuple(q) for pav in edificio.pavimentos for v in pav.vigas for q in v.pontos]
        pontos += [q[:2] for b in edificio.barras_metalicas for q in (b.inicio, b.fim)]
        pontos = pontos or [(0.0, 0.0)]
        xs = xs or {_mm(v): "-" for v in (min(p[0] for p in pontos), max(p[0] for p in pontos))}
        ys = ys or {_mm(v): "-" for v in (min(p[1] for p in pontos), max(p[1] for p in pontos))}
    niveis = {_mm(i.cota): i.nome for i in edificio.instancias()}

    def passos(d):
        v = sorted(d)
        return " ".join(f"{q:g}" for q in (v[0], *(round(b - a, 3) for a, b in zip(v, v[1:]))))

    def nomes(d):
        return " ".join((d[k] or "-").replace(" ", "_") for k in sorted(d))
    return {"nome": "Estructo", "x": passos(xs), "y": passos(ys), "z": " ".join(f"{q:g}" for q in sorted(niveis)),
            "rotulo_x": nomes(xs), "rotulo_y": nomes(ys), "rotulo_z": nomes(niveis), "folga": 2000.0}
