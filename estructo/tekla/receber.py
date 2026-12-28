"""Peças do Tekla Structures → edifício do Estructo (TK.1), a partir do que `ponte/PonteTekla.cs ler` devolve. Sem Qt.

O modelo do Tekla não tem pavimento, pilar contínuo nem painel de laje: tem barras e placas. Aqui a peça de prumo vira pilar (as
empilhadas, um pilar só, com um lance por pavimento), a deitada vira viga, a placa horizontal vira laje de painel a painel e o resto
do aço vira barra metálica. A peça que saiu do Estructo traz a identificação, o nome e o pavimento e volta a eles. O que não tem
correspondente fica fora e é dito no relatório.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field, replace

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from estructo.geometria.solidos import _anti_horario
from estructo.geometria.solidos_calice import ENCHIMENTO
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import barras_metalicas as bm
from estructo.modelo.elementos import Eixo, Escada, Laje, LancePilar, Pilar, Viga
from estructo.modelo.perfis_metalicos import flexivel
from estructo.tekla import perfis as tp
from estructo.tekla import curvas, helicoidal, receber_componentes, receber_fundacoes, receber_ligacoes
from estructo.tekla.vinculo import chave_da_peca, guardar, identificar, ligada

TOL_NIVEL = 0.30          # m: a peça a até isto do nível é dele (viga e laje rebaixadas)
ENTRE_NIVEIS = 1.0        # m: distância mínima entre dois pavimentos
TOL_FACE = 0.05           # m: ponta de viga a até isto da face do apoio chega a ele
ALCANCE = 0.75            # m: o quanto a ponta da viga anda até o eixo do apoio
EMENDA_PILAR = 0.80       # m: vão entre dois lances do mesmo pilar (a altura da viga ou da laje)
EMENDA_VIGA = 1.00        # m: vão entre dois trechos da mesma viga (a largura do pilar)
ESPESSURA_LAJE = 0.60     # m: placa horizontal mais grossa que isto não é laje
PAREDE = 1.5              # m: barra deitada de concreto com altura maior que esta e cinco vezes a largura é parede
VIGA_CURTA = 0.30         # m
COBERTO = 0.60            # parte do painel coberta pela placa para ele ser laje
NOME = re.compile(r"^[A-Z]{1,3}\d+[A-Z]?$")
NAO_E_FURO = "recorte(s) que não é furo reto ficaram fora."
ONDE = {"fck": "nas vigas e lajes", "fck_pilares": "nos pilares", "fck_fundacoes": "nas fundações"}
FORA_DA_VOLTA = ("Muro", "Parede", "Cortina", "Escada", "Consolo", helicoidal.TIPO)
SECAO_NO_ARCO = 25.0      # mm: a caixa e o centro do perfil curvo lido até isto dos calculados
A_PRUMO = 0.002           # m: o pilar daqui que anda mais que isto de uma ponta à outra é inclinado; no feito no Tekla, 2 % do comprimento
FUNDACAO = re.compile(r"SAPATA|BLOCO|ESTACA|FOOTING|PILE|RADIER|TUBUL|CAISSON|ALAVANCA|STRAP", re.I)


@dataclass
class Peca:
    dados: dict
    linha: list            # m
    z0: float
    z1: float
    concreto: bool
    x: tuple = ()
    y: tuple = ()          # a altura da seção
    elemento: str = ""     # o elemento do Estructo que a criou
    ocorrencia: str = ""
    trecho: int = 0
    nivel: float = 0.0     # cota do pavimento a que pertence
    secao: tuple = ()
    contorno: list = field(default_factory=list)
    furos: list = field(default_factory=list)

    @property
    def direcao(self) -> tuple:
        """Do pé ao topo."""
        a, b = self.linha[0], self.linha[-1]
        c = math.dist(a, b)
        return tuple((q - r) / c for q, r in zip(b, a))

    @property
    def inclinado(self) -> bool:
        return len(self.linha) > 1 and math.dist(self.linha[0][:2], self.linha[-1][:2]) > 1e-6

    def eixo_em(self, z: float) -> tuple[float, float]:
        """O eixo do pilar na cota z, na reta dele."""
        (x, y, z0), d = self.linha[0], self.direcao
        return (x + (z - z0) * d[0] / d[2], y + (z - z0) * d[1] / d[2]) if self.inclinado else (x, y)

    @property
    def nome(self) -> str:
        return str(self.dados.get("nome") or "").strip()

    @property
    def tipo(self) -> str:
        return str(self.dados.get("tipo") or "")


def _m(p) -> tuple:
    return tuple(c / 1000.0 for c in p)


def _cruz(a, b) -> tuple:
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def _oposto(v) -> tuple:
    return tuple(-c for c in v)


def _unir(partes):
    return unary_union(partes) if partes else Polygon()


class _Leitura:
    def __init__(self, dados: dict, nome: str):
        self.dados = dados
        self.avisos: list[str] = [str(a) for a in dados.get("avisos", ())]
        self.fora: Counter = Counter()
        self.itens = {i["nome"]: i for i in dados.get("perfis", ())}
        self.trocados: dict[str, str] = {}
        self.e = Edificio(nome=nome)
        self.origem: dict[str, list[Peca]] = {}                    # peças do Tekla de cada elemento montado
        self.pilares: list[Peca] = []
        self.vigas: list[Peca] = []
        self.barras: list[Peca] = []
        self.lajes: list[Peca] = []
        self.fundacoes: list[Peca] = []
        self.helicoidais: list[Peca] = []
        self.chapas: list[Peca] = []                               # TK.5
        self.chumbadores: list[Peca] = []
        self.grupos: dict[str, list[dict]] = {}                    # os grupos de parafusos e as soldas do Tekla de cada um montado
        self.componentes: dict[str, receber_componentes.Lido] = {}   # os do Tekla que não estavam aqui como peças soltas (TK.5c)
        self.hastes: dict[str, list] = {}                                    # as pontas de cada chumbador (TK.5)
        self.recusadas: dict[str, str] = {}                        # AS.4m: elemento → por que a barra dele não vem
        self.quebradas: set[str] = set()                           # escadas helicoidais a que faltam placas, ou com alguma fora do lugar
        self.grossas: list[Peca] = []                              # placas grossas demais para laje: fundação, se houver pilar ou estaca
        for d in dados.get("pecas", ()):
            self._classificar(d)
        self._reunir_calices()
        self._tirar_blocos()

    # --- o que é cada peça ------------------------------------------------------------------------------------------
    def _classificar(self, d: dict) -> None:
        concreto = tp.eh_concreto(d)
        if not concreto and "STEEL" not in (d.get("tipo_material") or "STEEL").upper():
            self.fora["peças de outros materiais"] += 1
            return
        tipo = str(d.get("tipo") or "")
        if ENCHIMENTO in (tipo, d.get("tipo_alheio")):                    # PRE.14b: sai do cálice, que volta com a fundação
            return
        if d.get("tipo_alheio") in FORA_DA_VOLTA:                         # a cópia, feita no Tekla, do que não volta
            tipo = d["tipo_alheio"]
        if tipo in ("Bloco", "Estaca", "Sapata", "VigaAlavanca", "Tubulao", "Tubulão") or (not tipo and concreto and (d.get("fundacao") or
                "FOOTING" in str(d.get("tipo_viga", "")) or FUNDACAO.search(str(d.get("nome") or "")))):
            self._fundacao(d)
            return
        if tipo == helicoidal.TIPO and not d.get("tipo_alheio") and d.get("classe") == "ContourPlate":
            self.helicoidais.append(self._peca(d, concreto))
            return
        if d.get("tipo") == "Chumbador" and not concreto:
            self.chumbadores.append(self._peca(d, concreto))
            return
        if tipo in FORA_DA_VOLTA:
            self.fora["muros, paredes, escadas e consolos"] += 1
            return
        p = self._peca(d, concreto)
        if d.get("classe") == "ContourPlate":
            self._placa(p)
        else:
            self._barra(p)

    @staticmethod
    def _peca(d: dict, concreto: bool) -> Peca:
        return Peca(d, [_m(q) for q in d.get("linha", ())], d["minimo"][2] / 1000.0, d["maximo"][2] / 1000.0, concreto,
                    tuple(d.get("eixo_x", ())), tuple(d.get("eixo_y", ())), *chave_da_peca(d.get("id")))

    def _fundacao(self, d: dict) -> None:
        """A sapata e o bloco, em placa ou em peça de prumo, ficam com o contorno em planta; a estaca, com a seção."""
        p = self._peca(d, True)
        if d.get("classe") == "ContourPlate":
            pontos = [_m(q["p"]) for q in d.get("contorno", ())]
            planta = Polygon([q[:2] for q in pontos]).buffer(0) if len(pontos) > 2 else Polygon()
            if planta.geom_type == "Polygon" and planta.area > 0.01 and max(q[2] for q in pontos) - min(q[2] for q in pontos) < 0.005:
                p.contorno = [tuple(q) for q in planta.exterior.coords[:-1]]
        elif len(p.linha) > 1 and math.dist(p.linha[0][:2], p.linha[-1][:2]) < 0.02 * math.dist(p.linha[0], p.linha[-1]):
            h, w = (float(d.get(k) or 0.0) / 1000.0 for k in ("height", "width"))
            if h and w:
                p.secao = ("Circular", w) if (d.get("tipo_perfil") or "").upper() == "RU" else ("Retangular", w, h)
                p.contorno = [tuple(q) for q in self._secao_em_planta(p).exterior.coords[:-1]]
        elif len(p.linha) > 1:                                             # deitada: a viga-alavanca
            h, w = (float(d.get(k) or 0.0) / 1000.0 for k in ("height", "width"))
            p.secao = ("Retangular", w, h) if h and w else ()
        self.fundacoes.append(p)

    def _placa(self, p: Peca) -> None:
        if not p.concreto:
            self.chapas.append(p)
            return
        p.contorno = [_m(q["p"]) for q in p.dados.get("contorno", ())]
        if any(q.get("chanfro") not in (None, "CHAMFER_NONE") for q in p.dados.get("contorno", ())):
            self.avisos.append(f"{p.nome}: os cantos chanfrados ou arredondados da placa entraram vivos.")
        zs = [q[2] for q in p.contorno]
        if len(p.contorno) < 3 or max(zs) - min(zs) > 0.005:
            self.fora["placas inclinadas ou verticais"] += 1
            return
        planta = Polygon([q[:2] for q in p.contorno]).buffer(0)
        x0, y0, x1, y1 = planta.bounds
        espessura = p.z1 - p.z0
        furos = [c for c in p.dados.get("cortes", ()) if c.get("classe") == "ContourPlate"]
        outros = len(p.dados.get("cortes", ())) - len(furos)
        if outros:
            self.avisos.append(f"{p.nome}: {outros} {NAO_E_FURO}")
        p.furos = [f for c in furos if (f := Polygon([_m(q["p"])[:2] for q in c.get("contorno", ())]).buffer(0)).area > 1e-6]
        if p.tipo == "Pilar" or (not p.tipo and espessura > max(x1 - x0, y1 - y0)):
            p.secao = ("Poligonal", tuple(planta.exterior.coords)[:-1])
            c = planta.centroid
            p.linha = [(c.x, c.y, p.z0), (c.x, c.y, p.z1)]
            self.pilares.append(p)
        elif p.tipo == "Laje" or espessura <= ESPESSURA_LAJE:
            if ":nervuras" in str(p.dados.get("id")):
                self.fora["nervuras (a laje volta maciça; refaça o tipo dela)"] += 1
                return
            p.contorno = [tuple(q) for q in tuple(planta.exterior.coords)[:-1]]
            self.lajes.append(p)
        else:
            p.contorno = [tuple(q) for q in tuple(planta.exterior.coords)[:-1]]
            self.grossas.append(p)

    def _reunir_calices(self) -> None:
        """PRE.14b: a fundação com cálice sai em placas empilhadas (`solidos_calice.em_faixas`) e volta como uma peça só, até o topo do bloco
        ou da sapata. O pilar volta até o nível da planta, sem o trecho embutido."""
        grupos: dict[tuple, list[Peca]] = {}
        for p in self.fundacoes:
            if ":faixa" in str(p.dados.get("id")) and p.contorno:
                grupos.setdefault((p.elemento, p.ocorrencia), []).append(p)
        for placas in grupos.values():
            base = min(placas, key=lambda q: q.z0)
            planta = Polygon(base.contorno)
            # as placas do maciço têm a planta da de baixo; as do colarinho ficam dentro dela
            macico = [q for q in placas if Polygon(q.contorno).symmetric_difference(planta).area < 0.01 * planta.area]
            alto = max(q.z1 for q in placas)
            base.z1 = max(q.z1 for q in macico)
            base.dados = {**base.dados, "volume": planta.area * (base.z1 - base.z0) * 1e9, "topo_do_calice": alto}
            saem = {id(q) for q in placas} - {id(base)}
            self.fundacoes = [q for q in self.fundacoes if id(q) not in saem]
            for q in self.pilares:
                if len(q.linha) > 1 and base.z0 < q.z0 < alto - 1e-6 and q.z1 > alto and planta.contains(Point(q.linha[0][:2])):
                    q.linha = [(*q.linha[0][:2], alto), *q.linha[1:]]
                    q.z0 = alto

    def _tirar_blocos(self) -> None:
        """A placa em que um pilar nasce, sem outro pilar embaixo, é bloco ou sapata, não laje; a que tem estacas embaixo também."""
        estacas = [q for q in self.fundacoes if q.secao and q.secao[0] == "Circular"]
        for p in [q for q in (*self.lajes, *self.grossas) if not q.tipo]:
            planta = Polygon(p.contorno)
            dentro = [q for q in self.pilares if planta.contains(Point(q.linha[0][:2]))]
            sobre = any(abs(q.z0 - p.z1) <= 0.10 for q in dentro) and all(q.z0 > p.z0 - 0.01 for q in dentro) and planta.area < 40.0 * len(dentro)
            if sobre or any(p.z0 - 0.10 <= q.z1 < p.z1 and planta.contains(Point(q.linha[0][:2])) for q in estacas):
                lista = self.lajes if p in self.lajes else self.grossas
                lista.remove(p)
                self.fundacoes.append(p)
                self.avisos = [a for a in self.avisos if not (a.startswith(f"{p.nome}: ") and a.endswith(NAO_E_FURO))]    # é o chanfro
        if self.grossas:
            self.fora["placas grossas de concreto"] += len(self.grossas)

    def _barra(self, p: Peca) -> None:
        if len(p.linha) < 2 or math.dist(p.linha[0], p.linha[-1]) < 0.05:
            self.fora["peças sem comprimento"] += 1
            return
        a, b = p.linha[0], p.linha[-1]
        c = math.dist(a, b)
        anda = math.hypot(b[0] - a[0], b[1] - a[1])
        prumo = anda < (A_PRUMO if p.tipo == "Pilar" else 0.02 * c)
        if p.concreto:
            h, w = (float(p.dados.get(k) or 0.0) / 1000.0 for k in ("height", "width"))
            codigo = (p.dados.get("tipo_perfil") or "").upper()
            if not (h and w):
                self.fora["peças de concreto sem as medidas da seção"] += 1
                return
            redonda = codigo == "RU"
            if codigo not in ("B", "RU", ""):
                self.avisos.append(f"{p.nome}: a seção {p.dados.get('perfil')} entrou como o retângulo {w * 100:g} × {h * 100:g} cm.")
            p.secao = ("Circular", w) if redonda else ("Retangular", w, h)
        else:
            nome = str(p.dados.get("perfil") or "")
            if (p.dados.get("tipo_perfil") or "").upper() == "B" or re.match(r"(PL|CH|FL|FB|BL|BARRA|CHAPA)\d", nome.upper()):
                self.chapas.append(p)
                return
            perfil, igual = tp.perfil_do_estructo(p.dados, self.itens.get(nome))
            if not perfil or flexivel(perfil) and not p.tipo.startswith("Barra"):          # MET.39: a redonda solta do Tekla pode ser chumbador ou pino
                self.fora["peças de aço com perfil que o Estructo não tem"] += 1
                return
            if not igual:
                self.trocados[nome] = perfil
            p.secao = ("Aço", perfil)
            if p.dados.get("arco"):
                self.barras.append(p)
                return
        if prumo and not p.tipo.startswith("Barra"):
            if a[2] > b[2]:
                p.linha.reverse()
            p.linha = [(*p.linha[0][:2], p.linha[0][2]), (*p.linha[0][:2], p.linha[-1][2])]
            self._abas_trocadas(p)
            self.pilares.append(p)
        elif len(p.linha) == 2 and self._e_pilar_inclinado(p, anda, abs(b[2] - a[2])):
            if a[2] > b[2]:
                p.linha.reverse()
            # a peça enviada passa dos níveis e é cortada neles; a feita no Tekla acaba na seção, e vale a ponta do eixo
            p.z0, p.z1 = max(p.z0, p.linha[0][2]), min(p.z1, p.linha[-1][2])
            p.linha = [(*p.eixo_em(z), z) for z in (p.z0, p.z1)]
            self._abas_trocadas(p)
            self.pilares.append(p)
        elif p.concreto:
            if not p.tipo and p.secao[0] == "Retangular" and p.secao[2] >= PAREDE and p.secao[2] >= 5 * p.secao[1]:
                self.fora["muros, paredes, escadas e consolos"] += 1
            elif p.secao[0] == "Circular":
                self.fora["barras redondas de concreto deitadas"] += 1
            else:
                self.vigas.append(p)
        elif not self._de_cabeca_para_baixo(p, a, b) and (
                p.tipo == "Viga" or (not p.tipo and abs(a[2] - b[2]) < 0.01 and abs(self._altura_do_aco(p, a, b)[2]) > 0.999)):
            self.vigas.append(p)
        else:
            self.barras.append(p)

    def _de_cabeca_para_baixo(self, p: Peca, a, b) -> bool:
        """O T ou o I de mesas diferentes com a mesa de cima para baixo: a viga do Estructo não gira, a barra sim."""
        from estructo.modelo.perfis_metalicos import perfil
        return p.secao[0] == "Aço" and ((q := perfil(p.secao[1])).forma == "T" or bool(q.mesas)) and self._altura_do_aco(p, a, b)[2] < 0

    def _abas_trocadas(self, p: Peca) -> None:
        """O pilar do Estructo sempre sobe. Lançado de cima para baixo no Tekla, a cantoneira de abas desiguais fica espelhada, o que giro nenhum
        desfaz (D-3572)."""
        from estructo.modelo.perfis_metalicos import perfil
        if p.secao[0] != "Aço" or (q := perfil(p.secao[1])).forma != "L" or q.h == q.b:
            return
        if sum((b - a) * x for a, b, x in zip(p.linha[0], p.linha[-1], p.x)) < 0:
            self.avisos.append(f"{p.nome}: o pilar {q.nome} foi lançado de cima para baixo no Tekla e entrou com as abas trocadas de lado; "
                               "use o perfil com as medidas das abas trocadas.")

    @staticmethod
    def _e_pilar_inclinado(p: Peca, anda: float, sobe: float) -> bool:
        """O que saiu daqui como pilar; o de concreto feito no Tekla que sobe mais do que anda, ou lançado como pilar. O aço inclinado feito
        no Tekla é barra."""
        if p.tipo:
            return p.tipo == "Pilar" and sobe > 0.05
        return p.concreto and (sobe > anda or p.dados.get("tipo_viga") == "COLUMN" and sobe > 0.05)

    @staticmethod
    def _altura_do_aco(p: Peca, a, b) -> tuple:
        """A direção da altura do perfil para a barra lançada de a a b (o inverso de `enviar.altura_no_tekla`)."""
        from estructo.modelo.perfis_metalicos import perfil
        c = math.dist(a, b)
        x = tuple((q - r) / c for q, r in zip(b, a))
        h, forma = p.y, perfil(p.secao[1]).forma
        if forma in ("U", "Ue"):                        # a abertura do U fica em x × h
            return _cruz(x, _cruz(p.x, h))
        if forma == "L":                                # o canto da cantoneira fica em (h × x) − h
            mesmo = sum(q * r for q, r in zip(x, p.x)) > 0
            return _cruz(x, h) if mesmo else h
        return h

    # --- pavimentos -------------------------------------------------------------------------------------------------
    def niveis(self) -> None:
        marcados: dict[float, str] = {}
        for p in (*self.vigas, *self.lajes, *self.pilares, *self.helicoidais):
            nome, _s, cota = str(p.dados.get("pavimento") or "").rpartition("|")
            try:
                marcados.setdefault(round(float(cota), 3), nome)
            except ValueError:
                continue
        rotulos = self._rotulos()
        pesos: Counter = Counter()
        for p in (*self.lajes, *self.vigas):
            if not p.dados.get("pavimento") and not (p in self.vigas and abs(p.linha[0][2] - p.linha[-1][2]) > 0.05):
                pesos[round(self._topo(p), 2)] += 5 if p.contorno else 1
        cotas = sorted(marcados)
        maior = max(pesos.values(), default=0)
        for z, _n in sorted(pesos.items(), key=lambda q: (-q[1], -q[0])):
            total = sum(n for w, n in pesos.items() if abs(w - z) <= TOL_NIVEL)
            if total >= max(1, 0.1 * maior) and all(abs(z - c) >= ENTRE_NIVEIS for c in cotas):
                # o nível é o do rótulo da malha do Tekla quando há um ali; senão, o topo mais comum
                cotas.append(next((r for r in rotulos if abs(r - z) <= 0.10), z))
        bases = [p.z0 for p in self.pilares]
        topos = [p.z1 for p in self.pilares]
        if not cotas and topos:
            cotas.append(max(topos))
        if bases and all(min(bases) < c - TOL_NIVEL for c in cotas):
            cotas.append(round(next((r for r in rotulos if abs(r - min(bases)) <= 0.10), min(bases)), 3))
        if not cotas and self.barras:
            cotas = [round(min(p.z0 for p in self.barras), 3), round(max(p.z1 for p in self.barras), 3)]
        cotas = sorted(set(cotas))
        usados: Counter = Counter()
        for k, c in enumerate(cotas):
            nome = marcados.get(round(c, 3)) or next((n for r, n in rotulos.items() if abs(r - c) <= 0.02 and re.search(r"[A-Za-zÀ-ú]{3}", n)), "")
            base = k == 0 and len(cotas) > 1 and not any(abs(self._topo(p) - c) <= TOL_NIVEL for p in self.lajes)
            nome = nome or ("Fundação" if base else f"Pavimento {k}")
            usados[nome] += 1
            nome = nome if usados[nome] == 1 else f"{nome} ({usados[nome]})"
            tipo = ("Fundação" if base else next((t for t in ("Térreo", "Subsolo", "Cobertura", "Reservatório", "Ático", "Barrilete", "Mezanino")
                                                    if nome.lower().startswith(t.lower())), "Cobertura" if k == len(cotas) - 1 and k else "Tipo"))
            self.e.pavimentos.append(Pavimento(nome, c, round(c - cotas[k - 1], 6) if k else 0.0, tipo))
        self.por_cota = {p.cota: p for p in self.e.pavimentos}
        self.cotas = cotas

    def _rotulos(self) -> dict[float, str]:
        saida: dict[float, str] = {}
        for m in sorted(self.dados.get("malhas", ()), key=lambda g: g.get("id") != "Estructo"):
            zs = _coordenadas(m.get("z", ""), relativas=False)
            for z, nome in zip(zs, str(m.get("rotulo_z", "")).split()):
                saida.setdefault(round((z + m.get("origem", (0, 0, 0))[2]) / 1000.0, 3), nome.replace("_", " "))
            if m.get("id") == "Estructo":
                break
        return saida

    @staticmethod
    def _topo(p: Peca) -> float:
        return p.z1

    def _nivel_da(self, p: Peca) -> float:
        """O pavimento que passa pela altura da peça (na viga invertida, o do fundo dela); senão, o primeiro acima."""
        dentro = [c for c in self.cotas if p.z0 - 0.05 <= c <= p.z1 + TOL_NIVEL]
        if dentro:
            return max(dentro)
        acima = [c for c in self.cotas if c > p.z1]
        return min(acima) if acima else self.cotas[-1]

    def _mais_perto(self, z: float) -> float:
        return min(self.cotas, key=lambda c: abs(c - z))

    # --- pilares ----------------------------------------------------------------------------------------------------
    def montar_pilares(self) -> None:
        filas: list[list[Peca]] = []
        for p in sorted(self.pilares, key=lambda q: (q.z0, q.linha[0])):
            x, y = p.linha[0][:2]
            for fila in filas:
                ultimo = fila[-1]
                if p.elemento and ultimo.elemento:
                    junto = p.elemento == ultimo.elemento
                else:
                    mesma_reta = sum(q * r for q, r in zip(p.direcao, ultimo.direcao)) > 0.9999
                    junto = (abs(p.z0 - ultimo.z1) <= EMENDA_PILAR and p.concreto == ultimo.concreto and mesma_reta
                             and self._secao_em_planta(ultimo, p.z0).buffer(0.02).contains(Point(x, y)))
                if junto:
                    fila.append(p)
                    break
            else:
                filas.append([p])
        for fila in filas:
            self._pilar(fila)
        self._numerar(self.e.pilares, "P", [(p.id, (p.x, p.y)) for p in self.e.pilares])

    def _secao_em_planta(self, p: Peca, z: float | None = None) -> Polygon:
        """O corte horizontal do pilar, na cota z (sem ela, no pé)."""
        if p.inclinado:
            return self._corte_do_inclinado(p, p.z0 if z is None else z)
        x, y = p.linha[0][:2]
        if p.secao[0] == "Poligonal":
            return Polygon(p.secao[1])
        if p.secao[0] == "Circular":
            return Point(x, y).buffer(p.secao[1] / 2, 12)
        if p.secao[0] == "Aço":
            from estructo.modelo.perfis_metalicos import perfil
            q = perfil(p.secao[1])
            b, h = q.b / 1000.0, q.h / 1000.0
            u = self._altura_do_aco(p, p.linha[0], p.linha[-1])
        else:
            _f, b, h = p.secao
            u = p.y
        return Polygon([(x + s * b / 2 * u[1] + t * h / 2 * u[0], y - s * b / 2 * u[0] + t * h / 2 * u[1])
                        for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))])

    def _corte_do_inclinado(self, p: Peca, z: float) -> Polygon:
        """A seção, perpendicular ao eixo, levada ao plano horizontal ao longo dele."""
        x = p.direcao
        if p.secao[0] == "Circular":
            y = _cruz(x, (0.0, 0.0, 1.0))
            c = math.hypot(*y)
            y, r = tuple(q / c for q in y), p.secao[1] / 2
            cantos = [(r * math.cos(math.pi * k / 24), r * math.sin(math.pi * k / 24)) for k in range(48)]
        else:
            if p.secao[0] == "Aço":
                from estructo.modelo.perfis_metalicos import perfil
                q = perfil(p.secao[1])
                b, h, y = q.b / 1000.0, q.h / 1000.0, self._altura_do_aco(p, p.linha[0], p.linha[-1])
            else:
                (_f, b, h), y = p.secao, p.y
            cantos = [(s * b / 2, t * h / 2) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        w, (cx, cy) = _cruz(y, x), p.eixo_em(z)
        pontos = [tuple(s * q + t * r for q, r in zip(w, y)) for s, t in cantos]
        return Polygon([(cx + q[0] - q[2] * x[0] / x[2], cy + q[1] - q[2] * x[1] / x[2]) for q in pontos])

    def _pilar(self, fila: list[Peca]) -> None:
        z0, z1 = fila[0].z0, max(p.z1 for p in fila)
        nasce, morre = self._mais_perto(z0), self._mais_perto(z1)
        nome = next((p.nome for p in fila if p.nome), "Pilar")
        if morre <= nasce:
            menores = [c for c in self.cotas if c < morre]
            if not menores:
                self.fora["pilares menores que um pavimento"] += 1
                return
            nasce = max(menores)
        inclinado = any(p.inclinado for p in fila)
        x, y = fila[0].eixo_em(nasce)
        pilar = Pilar(nome, x=x, y=y, nasce_pavimento_id=self.por_cota[nasce].id, morre_pavimento_id=self.por_cota[morre].id)
        formas = {p.secao[0] for p in fila}
        angulos = [self._angulo(p) for p in fila]
        iguais = (len(formas) == 1 and (inclinado or all(math.dist(p.linha[0][:2], (x, y)) <= 0.005 for p in fila))
                  and all(abs(math.remainder(a - angulos[0], math.pi)) < 1e-3 for a in angulos))
        pilar.forma = fila[0].secao[0] if iguais and fila[0].secao[0] in ("Retangular", "Circular") else "Poligonal"
        if inclinado and pilar.forma == "Poligonal" and formas != {"Aço"}:
            pilar.forma = fila[0].secao[0] if fila[0].secao[0] != "Poligonal" else "Retangular"
            self.avisos.append(f"{nome}: pilar inclinado com lances de formas ou giros diferentes; ficou o giro do primeiro.")
        if formas == {"Aço"}:
            pilar.forma = "Retangular"
            if not iguais:
                self.avisos.append(f"{nome}: lances de aço fora do eixo ou girados entre si; ficaram no eixo e no giro do primeiro.")
        troca = False
        if pilar.forma == "Retangular":
            pilar.angulo = angulos[0]
            if formas != {"Aço"}:
                pilar.angulo = math.remainder(pilar.angulo, math.pi)
                if not fila[0].elemento and abs(abs(pilar.angulo) - math.pi / 2) < 1e-3:       # b em X e h em Y, sem giro
                    pilar.angulo, troca = 0.0, True
            if abs(pilar.angulo) < 1e-6:
                pilar.angulo = 0.0
        anterior = nasce
        for c in (c for c in self.cotas if nasce < c <= morre):
            meio = (anterior + c) / 2
            p = min(fila, key=lambda q: max(q.z0 - meio, meio - q.z1, 0.0))
            pilar.lances.append(self._lance(p, pilar, self.por_cota[c].id, troca))
            anterior = c
        if inclinado:
            self._inclinar(pilar, fila, nasce, morre)
        if (folga := nasce - z0) > 0.02:
            pilar.rebaixo_base = round(folga, 4)
        elif folga < -0.05:
            self.avisos.append(f"{nome}: a base fica {-folga * 100:.0f} cm acima de {self.por_cota[nasce].nome}; o pilar foi levado até o nível.")
        if (folga := morre - z1) > 0.02:
            pilar.desnivel_topo = round(folga, 4)
        elif folga < -0.05:
            self.avisos.append(f"{nome}: o topo passa {-folga * 100:.0f} cm de {self.por_cota[morre].nome}; o pilar foi cortado no nível.")
        self.origem[pilar.id] = fila
        self.e.pilares.append(pilar)

    def _inclinar(self, pilar: Pilar, fila: list[Peca], nasce: float, morre: float) -> None:
        """O eixo do pilar inclinado (D-576): uma reta da base ao topo ou, se os lances não estão na mesma, quebrado em cada nível."""
        from estructo.modelo import pilar_inclinado as pi

        def desloca(z):
            p = min(fila, key=lambda q: max(q.z0 - z, z - q.z1, 0.0))
            return tuple(round(q - r, 6) for q, r in zip(p.eixo_em(z), (pilar.x, pilar.y)))
        pilar.inclinado = True
        pilar.topo_dx, pilar.topo_dy = desloca(morre)
        fora = max(math.dist((c[0] - pilar.x, c[1] - pilar.y), [(c[2] - nasce) / (morre - nasce) * q for q in (pilar.topo_dx, pilar.topo_dy)])
                   for p in fila for c in p.linha)
        if fora > 0.005 and len(pilar.lances) > 1:
            pilar.eixo_por_lance = True
            for lance in pilar.lances:
                lance.dx_topo, lance.dy_topo = desloca(next(p.cota for p in self.e.pavimentos if p.id == lance.pavimento_id))
        pi.atualizar(self.e, pilar)

    def _angulo(self, p: Peca) -> float:
        if p.secao[0] in ("Circular", "Poligonal"):
            return 0.0
        h = self._altura_do_aco(p, p.linha[0], p.linha[-1]) if p.secao[0] == "Aço" else p.y
        if p.inclinado:                                    # a seção volta ao prumo pela direção da inclinação
            x = p.direcao
            d = math.hypot(x[0], x[1])
            u = (x[0] / d, x[1] / d)
            s, t = h[0] * u[0] * x[2] + h[1] * u[1] * x[2] - h[2] * d, -h[0] * u[1] + h[1] * u[0]
            h = (s * u[0] - t * u[1], s * u[1] + t * u[0])
        return math.remainder(math.atan2(h[1], h[0]) - math.pi / 2, 2 * math.pi)

    def _lance(self, p: Peca, pilar: Pilar, pav_id: str, troca: bool) -> LancePilar:
        if p.secao[0] == "Aço":
            return LancePilar(pav_id, perfil=p.secao[1])
        if pilar.forma == "Circular":
            return LancePilar(pav_id, p.secao[1], p.secao[1])
        if pilar.forma == "Retangular":
            _f, b, h = p.secao
            return LancePilar(pav_id, *((h, b) if troca else (b, h)))
        pontos = tuple(self._secao_em_planta(p).exterior.coords)[:-1]
        pontos = _anti_horario(pontos)
        xs, ys = zip(*pontos)
        return LancePilar(pav_id, max(xs) - min(xs), max(ys) - min(ys), poligono=[(a - pilar.x, b - pilar.y) for a, b in pontos])

    # --- vigas ------------------------------------------------------------------------------------------------------
    def montar_vigas(self) -> None:
        for p in self.vigas:
            marcado = str(p.dados.get("pavimento") or "").rpartition("|")[2]
            try:
                p.nivel = min(self.cotas, key=lambda c: abs(c - float(marcado)))
            except ValueError:
                p.nivel = self._nivel_da(p)
        soltas = [p for p in self.vigas if not p.concreto and not p.tipo and abs(p.nivel - self._topo(p)) > TOL_NIVEL]
        curtas = [p for p in self.vigas if p.concreto and not p.tipo and math.dist(p.linha[0], p.linha[-1]) < VIGA_CURTA]
        if curtas:
            self.fora[f"trechos de viga com menos de {VIGA_CURTA * 100:g} cm"] += len(curtas)
        self.barras += soltas                                      # aço deitado longe de qualquer nível: barra, não viga
        grupos: dict = {}
        for p in self.vigas:
            if p in soltas or p in curtas:
                continue
            chave = (p.elemento, p.ocorrencia) if p.elemento else (id(p),)
            grupos.setdefault(chave, []).append(p)
        prontas = [self._viga(g) for g in self._emendar(list(grupos.values()))]
        por_nivel: dict[float, list] = {}
        for v, nivel, h in prontas:
            por_nivel.setdefault(nivel, []).append((v, h))
        for nivel, lista in por_nivel.items():
            pav = self.por_cota[nivel]
            pav.vigas = [v for v, _h in lista]
            self._levar_aos_eixos(nivel, pav.vigas)
            from estructo.modelo.numeracao import cg_da_polilinha, ordem_das_vigas, viga_horizontal
            self._numerar(pav.vigas, "V", [(v.id, cg_da_polilinha(v.pontos), viga_horizontal(v.pontos)) for v in pav.vigas], ordem_das_vigas)

    @staticmethod
    def _emendar(grupos: list[list[Peca]]) -> list[list[Peca]]:
        """Trechos de concreto de mesmo nome, seção e nível, na mesma reta e separados por menos que um pilar: uma viga só."""
        saida: list[list[Peca]] = []
        for g in grupos:
            p = g[0]
            for outro in saida:
                q = outro[0]
                if (p.elemento or q.elemento or not p.concreto or not q.concreto or p.nome != q.nome or p.nivel != q.nivel
                        or len(p.linha) > 2 or len(q.linha) > 2 or math.dist(p.secao[1:], q.secao[1:]) > 1e-3 or abs(p.z1 - q.z1) > 0.005
                        or abs(p.linha[0][2] - p.linha[-1][2]) > 0.005):
                    continue
                if any(_na_mesma_reta(p.linha, r.linha) for r in outro):
                    outro.append(p)
                    break
            else:
                saida.append(list(g))
                continue
        return saida

    def _viga(self, grupo: list[Peca]) -> tuple[Viga, float, float]:
        p = grupo[0]
        if len(grupo) == 1:
            pontos = [q[:2] for q in p.linha]
            a, b = p.linha[0], p.linha[-1]
        else:
            trechos: dict[int, list[Peca]] = {}
            for q in grupo:
                trechos.setdefault(q.trecho, []).append(q)
            retas = [_extremos([s[:2] for q in trechos[k] for s in (q.linha[0], q.linha[-1])], trechos[k][0].linha) for k in sorted(trechos)]
            pontos = [retas[0][0]]
            for r, s in zip(retas, retas[1:]):
                pontos.append(_cruzamento(r, s) or r[1])
            pontos.append(retas[-1][1])
            # dentro do trecho, a altura menor é só o recorte de uma viga que cruza: vale a peça mais longa
            maiores = [max(lista, key=lambda q: math.dist(q.linha[0], q.linha[-1])) for _k, lista in sorted(trechos.items())]
            p = maiores[0]
            inteiras = [q for q in grupo if q.secao == p.secao and abs(q.z1 - q.z0 - p.z1 + p.z0) < 0.005]     # sem as recortadas
            zs = sorted((q for g in inteiras for q in (g.linha[0], g.linha[-1])), key=lambda q: math.dist(q[:2], pontos[0]))
            a, b = zs[0], zs[-1]
            if len({(round(q.secao[1], 3), round(q.secao[2], 3)) if q.concreto else q.secao for q in maiores}) > 1:
                self.avisos.append(f"{p.nome}: trechos com seções diferentes; a viga ficou com a do primeiro.")
        viga = Viga(p.nome or "Viga", pontos=[tuple(q) for q in pontos])
        if p.concreto:
            _f, viga.b, viga.h = p.secao
            viga.b, viga.h = round(viga.b, 4), round(viga.h, 4)
            if abs(p.y[2]) < 0.95:
                self.avisos.append(f"{p.nome}: a viga girada em torno do eixo entrou de pé.")
        else:
            from estructo.modelo.elementos import sincronizar_perfil
            from estructo.modelo.perfis_metalicos import perfil
            viga.perfil = p.secao[1]
            sincronizar_perfil(viga)
            if perfil(viga.perfil).forma in ("U", "Ue", "L") and self._altura_do_aco(p, a, b)[2] < 0:
                viga.pontos.reverse()                              # o U abre para a esquerda do sentido de lançamento
                a, b = b, a
        viga.dfs = round(p.nivel - (a[2] + viga.h / 2), 4) + 0.0
        fim = round(p.nivel - (b[2] + viga.h / 2), 4) + 0.0
        if abs(fim - viga.dfs) > 0.005:
            viga.dfs_fim = fim
        self.origem[viga.id] = grupo
        return viga, p.nivel, viga.h

    def _levar_aos_eixos(self, nivel: float, vigas: list[Viga]) -> None:
        """No Tekla a viga vai de face a face; no Estructo, de eixo a eixo dos apoios."""
        pilares = []
        for p in self.pilares:
            if p.z0 < nivel - 0.05 and p.z1 > nivel - 1.0 or p.z0 <= nivel < p.z1:
                pilares.append(self._secao_em_planta(p, nivel))
        faixas = [LineString(v.pontos).buffer(v.b / 2, cap_style="flat") for v in vigas]
        novos = []
        for k, v in enumerate(vigas):
            pontos = list(v.pontos)
            for ponta, vizinho in ((0, 1), (-1, -2)):
                e, i = pontos[ponta], pontos[vizinho]
                c = math.dist(e, i)
                u = ((e[0] - i[0]) / c, (e[1] - i[1]) / c)
                destino = self._no_pilar(e, u, pilares)
                if destino is None:
                    for j, w in enumerate(vigas):
                        if j == k or faixas[j].distance(Point(e)) > TOL_FACE:
                            continue
                        for r in zip(w.pontos, w.pontos[1:]):
                            q = _cruzamento((i, e), r)
                            if q is not None and math.dist(q, e) <= ALCANCE and LineString(r).distance(Point(q)) <= ALCANCE:
                                destino = q
                                break
                        if destino is not None:
                            break
                if destino is not None and math.dist(destino, i) > 0.05:
                    novos.append((v, ponta, destino))
        for v, ponta, destino in novos:
            v.pontos[ponta] = (round(destino[0], 6), round(destino[1], 6))

    @staticmethod
    def _no_pilar(e, u, pilares):
        for secao in pilares:
            if secao.distance(Point(e)) > TOL_FACE:
                continue
            c = secao.centroid
            s = (c.x - e[0]) * u[0] + (c.y - e[1]) * u[1]
            q = (e[0] + s * u[0], e[1] + s * u[1])
            if abs(s) <= ALCANCE and secao.buffer(TOL_FACE).contains(Point(q)):
                return q
        return None

    # --- lajes ------------------------------------------------------------------------------------------------------
    def montar_lajes(self) -> None:
        por_nivel: dict[float, dict] = {}
        for p in self.lajes:
            marcado = str(p.dados.get("pavimento") or "").rpartition("|")[2]
            try:
                nivel = min(self.cotas, key=lambda c: abs(c - float(marcado)))
            except ValueError:
                nivel = self._nivel_da(p)
            chave = (p.elemento, p.ocorrencia) if p.elemento else (id(p),)
            por_nivel.setdefault(nivel, {}).setdefault(chave, []).append(p)
        for nivel, grupos in por_nivel.items():
            self._lajes_do_nivel(nivel, list(grupos.values()))

    def _lajes_do_nivel(self, nivel: float, grupos: list[list[Peca]]) -> None:
        from estructo.modelo.contorno_lajes import _no_painel, eixos_dos_paineis, secoes_dos_pilares
        from estructo.planta import paineis
        pav = self.por_cota[nivel]
        pilares = secoes_dos_pilares(self.e, pav.id)
        colunas = _unir([Polygon(q) for q in pilares])
        faixas = _unir([LineString(v.pontos).buffer(v.b / 2, cap_style="square") for v in pav.vigas] + [Polygon(q) for q in pilares])
        quadros = []
        for q in paineis(eixos_dos_paineis(pav.vigas, pav.bordos, pilares)):
            area = Polygon(q).buffer(0)
            quadros.append((list(q), area, area.difference(faixas)))
        tomados: set[int] = set()
        for pecas in sorted(grupos, key=lambda g: -sum(Polygon(p.contorno).area for p in g)):
            p = pecas[0]
            planta = _unir([Polygon(q.contorno) for q in pecas]).buffer(0)
            furos = [f for q in pecas for f in q.furos]
            cheia = planta.difference(_unir(furos)) if furos else planta
            sobra, quantas, juntos = planta, 0, []
            for k, (contorno, area, livre) in enumerate(quadros):
                if livre.area < 0.05 or cheia.intersection(livre).area < COBERTO * livre.area:
                    continue
                quantas += 1
                sobra = sobra.difference(area)
                if k in tomados:
                    self.avisos.append(f"{pav.nome}: a placa {p.nome} repete um painel que já tem laje; ficou fora.")
                    continue
                tomados.add(k)
                if p.elemento:                                     # a laje do Estructo pode ter vindo de vários painéis
                    juntos.append(area)
                    continue
                self._laje(pav, pecas, contorno, [f for f in furos if f.intersection(area).area > 0.5 * f.area],
                           [x.id for x in pav.vigas if _no_painel(x.pontos, contorno)])
            uniao = _unir(juntos)
            for area in getattr(uniao, "geoms", [uniao]) if juntos else ():
                contorno = list(area.simplify(1e-6).exterior.coords)[:-1]
                self._laje(pav, pecas, contorno, [f for f in furos if f.intersection(area).area > 0.5 * f.area],
                           [x.id for x in pav.vigas if _no_painel(x.pontos, contorno)])
            if quantas:
                sobra = sobra.difference(faixas)
            for resto in getattr(sobra.buffer(-0.075, join_style="mitre"), "geoms", [sobra.buffer(-0.075, join_style="mitre")]):
                if resto.geom_type != "Polygon" or resto.area < 0.05:
                    continue
                inteiro = _sem_os_pilares(resto.buffer(0.075, join_style="mitre").simplify(0.002), colunas)
                contorno = self._ate_os_eixos(tuple(inteiro.exterior.coords)[:-1], pav.vigas)
                self._laje(pav, pecas, contorno, [f for f in furos if f.intersection(inteiro).area > 0.5 * f.area], [])
        self._numerar(pav.lajes, "L", [(lj.id, tuple(Polygon(lj.contorno).centroid.coords)[0]) for lj in pav.lajes])

    def _laje(self, pav, pecas: list[Peca], contorno, furos, vigas) -> None:
        p = pecas[0]
        contorno = _anti_horario(contorno)
        dentro = Polygon(contorno)
        laje = Laje(p.nome or "Laje", contorno=[(round(x, 6), round(y, 6)) for x, y in contorno], espessura=round(p.z1 - p.z0, 4),
                    rebaixo=round(pav.cota - p.z1, 4) + 0.0, vigas_contorno=vigas)
        for f in furos:
            if dentro.buffer(-0.005).contains(f):
                laje.furos.append([(round(x, 6), round(y, 6)) for x, y in _anti_horario(tuple(f.simplify(0.001).exterior.coords)[:-1])])
            else:
                self.avisos.append(f"{pav.nome}: um furo na borda da laje {laje.nome} ficou fora.")
        if laje.furos and any(Polygon(f).contains(dentro.centroid) for f in laje.furos):     # o título fica no concreto
            c = dentro.buffer(-0.10).difference(_unir([Polygon(f) for f in laje.furos])).representative_point()
            laje.deslocamento_titulo = (round(c.x - dentro.centroid.x, 3), round(c.y - dentro.centroid.y, 3))
        self.origem[laje.id] = pecas
        pav.lajes.append(laje)

    @staticmethod
    def _ate_os_eixos(contorno, vigas) -> list:
        """O lado do contorno que está na face de uma viga vai para o eixo dela."""
        lados = [(a, b) for a, b in zip(contorno, (*contorno[1:], contorno[0])) if math.dist(a, b) > 1e-6]
        novos = []
        for a, b in lados:
            c = math.dist(a, b)
            u = ((b[0] - a[0]) / c, (b[1] - a[1]) / c)
            meio = Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            alvo = None
            for v in vigas:
                for q, r in zip(v.pontos, v.pontos[1:]):
                    d = math.dist(q, r)
                    if d < 1e-6 or abs(u[0] * (r[1] - q[1]) - u[1] * (r[0] - q[0])) / d > 0.01:
                        continue
                    if abs(LineString((q, r)).distance(meio) - v.b / 2) <= 0.012:
                        alvo = (q, r)
            novos.append(alvo or (a, b))
        juntos = [r for k, r in enumerate(novos) if r != novos[k - 1]] or novos
        if len(juntos) < 3:
            return list(contorno)
        pontos = []
        for k, (r, s) in enumerate(zip(juntos, (*juntos[1:], juntos[0]))):
            q = _cruzamento(r, s)
            pontos.append(q or r[1])
        novo = Polygon(pontos)
        return pontos if novo.is_valid and novo.area >= 0.95 * Polygon(contorno).area else list(contorno)

    # --- escadas helicoidais ----------------------------------------------------------------------------------------
    def montar_escadas(self) -> None:
        grupos: dict[tuple, list[Peca]] = {}
        for p in self.helicoidais:
            grupos.setdefault((p.elemento, p.ocorrencia), []).append(p)
        for (elemento, _o), pecas in grupos.items():
            lida, nome = helicoidal.ler([p.dados for p in pecas]), pecas[0].nome or "Escada"
            if lida is None:
                self.quebradas.add(elemento)
                self.avisos.append(f"{nome}: a escada helicoidal tem placas a menos ou fora do lugar no Tekla; ficou fora.")
                continue
            try:
                marcado = float(str(pecas[0].dados.get("pavimento") or "").rpartition("|")[2])
            except ValueError:
                marcado = lida.pe + lida.subida
            cota = self._mais_perto(marcado)
            desce = round(cota - lida.pe, 4) + 0.0
            escada = Escada(nome, **lida.campos, desnivel_inicio=desce, desnivel_fim=round(desce - lida.subida, 4) + 0.0)
            self.origem[escada.id] = pecas
            self.por_cota[cota].escadas.append(escada)
        for pav in self.e.pavimentos:
            self._numerar(pav.escadas, "E", [(x.id, x.pontos[0]) for x in pav.escadas])

    # --- aço em qualquer posição -----------------------------------------------------------------------------------
    def montar_barras(self) -> None:
        for p in self.barras:
            funcao = p.tipo.partition(":")[2]
            if p.dados.get("arco"):
                self._barra_curva(p, funcao)
                continue
            if len(p.linha) > 2 and (p.elemento or p.dados.get("vinculo")):
                self._recusar(p, "no Tekla ela tem vários trechos")
                continue
            for a, b in zip(p.linha, p.linha[1:]):
                if math.dist(a, b) < bm.COMPRIMENTO_MINIMO:
                    continue
                a, b = (tuple(round(c, 6) for c in q) for q in (a, b))
                giro = bm.giro_para(a, b, self._altura_do_aco(p, a, b))
                barra = bm.BarraMetalica(p.nome or "Barra", inicio=a, fim=b, perfil=p.secao[1], angulo=round(giro, 9) + 0.0,
                                         funcao=funcao if funcao in bm.FUNCOES else bm.FUNCOES[0])
                if extremos := bm.do_tirante(barra.perfil):                        # MET.39
                    barra = replace(barra, **extremos, funcao=barra.funcao if barra.funcao in bm.FLEXIVEIS else bm.PASSAM[0])
                self.origem[barra.id] = [p]
                self.e.barras_metalicas.append(barra)
        self._numerar(self.e.barras_metalicas, bm.PREFIXO, [(b.id, tuple((q + r) / 2 for q, r in zip(b.inicio, b.fim))[:2])
                                                            for b in self.e.barras_metalicas])

    def _barra_curva(self, p: Peca, funcao: str) -> None:
        """AS.4m: o perfil curvo, com a linha no eixo dele. O que aqui não se curva fica fora, com o motivo."""
        arco = curvas.por_tres_pontos(*map(_m, p.dados["arco"]))
        if arco.abertura > curvas.VOLTA:
            self._recusar(p, "o arco tem mais de meia volta; divida-o em duas barras")
            return
        barra = bm.BarraMetalica(p.nome or "Barra", perfil=p.secao[1], funcao=funcao if funcao in bm.FUNCOES else bm.FUNCOES[0])
        curvas.por_no_arco(barra, arco, p.dados["quarto"])
        if erro := bm.erro_da_curva(barra):
            self._recusar(p, f"{p.secao[1]}: {erro.rstrip('.')}")
            return
        if p.dados.get("afasta", 0.0) > SECAO_NO_ARCO:
            self.avisos.append(f"{barra.nome}: a seção do perfil curvo não ficou onde se esperava; confira o giro e a posição dela.")
        self.origem[barra.id] = [p]
        self.e.barras_metalicas.append(barra)

    def _recusar(self, p: Peca, motivo: str) -> None:
        """A barra que não vem, com o motivo; `recusadas` diz ao «Atualizar» de quem ela é."""
        self.fora["perfis curvos que aqui não se curvam"] += 1
        self.avisos.append(f"{p.nome or 'Barra'}: {motivo}.")
        for i in {p.elemento, *(chave_da_peca(v)[0] for v in p.dados.get("vinculo") or ())} - {""}:
            self.recusadas[i] = motivo

    # --- eixos, materiais e nomes -----------------------------------------------------------------------------------
    def eixos(self) -> None:
        malhas = self.dados.get("malhas", ())
        m = next((g for g in malhas if g.get("id") == "Estructo"), malhas[0] if malhas else None)
        if m is None or abs(m["eixo_x"][0]) < 0.999999:
            return
        ox, oy, _oz = m["origem"]
        xs, ys = ([(c + o) / 1000.0 for c in _coordenadas(m[k], relativas=True)] for k, o in (("x", ox), ("y", oy)))
        if not xs or not ys:
            return
        f = 1.0
        for valores, rotulos, ponta in ((xs, m["rotulo_x"], lambda v: [(v, ys[0] - f), (v, ys[-1] + f)]),
                                        (ys, m["rotulo_y"], lambda v: [(xs[0] - f, v), (xs[-1] + f, v)])):
            for v, nome in zip(valores, str(rotulos).split()):
                if nome != "-":
                    self.e.eixos.append(Eixo(nome.replace("_", " "), pontos=ponta(v)))

    def materiais(self) -> None:
        for campo, pecas in (("fck", (*self.vigas, *self.lajes)), ("fck_pilares", self.pilares), ("fck_fundacoes", self.fundacoes)):
            achados = Counter(f for p in pecas if p.concreto and (f := tp.fck_do_material(p.dados.get("material", ""))))
            if not achados:
                continue
            setattr(self.e, campo, achados.most_common(1)[0][0])
            if len(achados) > 1:
                self.avisos.append(f"Concretos diferentes no modelo ({', '.join(f'C{f:g}' for f in sorted(achados))}): o edifício ficou com o "
                                   f"C{getattr(self.e, campo):g}, o mais usado {ONDE[campo]}.")

    @staticmethod
    def _numerar(elementos: list, prefixo: str, itens, ordem=None) -> None:
        """Fica o nome do Tekla quando ele já é um título (P12, V3A) e não se repete; os outros são numerados na ordem de leitura."""
        from estructo.modelo.numeracao import ordem_de_leitura
        contagem = Counter(x.nome for x in elementos)
        usados = {x.nome for x in elementos if NOME.match(x.nome) and contagem[x.nome] == 1}
        por_id, k = {x.id: x for x in elementos}, 1
        for i in (ordem or ordem_de_leitura)(itens):
            x = por_id[i]
            if x.nome in usados and contagem[x.nome] == 1:
                continue
            while f"{prefixo}{k}" in usados:
                k += 1
            x.nome = f"{prefixo}{k}"
            usados.add(x.nome)

    def fechar(self) -> None:
        from estructo.modelo.pre_moldado import METALICA
        portantes = [p.concreto for p in (*self.pilares, *self.vigas, *self.barras)]
        if portantes and not any(portantes):
            self.e.tipo_estrutura = METALICA
        self.avisos.insert(0, "As cargas não vêm do Tekla: lance-as nas vigas e lajes antes de processar.")
        if self.trocados:
            self.avisos.append("Perfis fora do catálogo do Estructo, trocados pelo mais parecido: "
                               + ", ".join(f"{a} → {b}" for a, b in sorted(self.trocados.items())) + ".")
        outros = self.dados.get("outros", {})
        for chave, texto in (("Reinforcement", "armaduras"),):
            if outros.get(chave):
                self.fora[texto] += outros[chave]
        if self.fora:
            self.avisos.append("Ficaram no Tekla, sem entrar: " + ", ".join(f"{n} {t}" for t, n in sorted(self.fora.items())) + ".")


def _sem_os_pilares(planta: Polygon, colunas) -> Polygon:
    """A placa recortada nos pilares volta ao canto vivo, quando isso a simplifica."""
    cheia = planta.union(colunas.intersection(planta.minimum_rotated_rectangle)).buffer(0.001, join_style="mitre").buffer(
        -0.001, join_style="mitre").simplify(0.002)
    return cheia if cheia.geom_type == "Polygon" and len(cheia.exterior.coords) < len(planta.exterior.coords) else planta


def _coordenadas(texto: str, relativas: bool) -> list[float]:
    """«0.0 5*5000.0» → as posições. Em X e Y cada número é o passo desde o anterior; em Z, a própria cota."""
    saida: list[float] = []
    for parte in str(texto).split():
        n, _s, passo = parte.rpartition("*")
        try:
            vezes, valor = int(n or 1), float(passo)
        except ValueError:
            continue
        for _ in range(vezes):
            saida.append(valor + (saida[-1] if relativas and saida else 0.0))
    return saida


def _na_mesma_reta(p, q) -> bool:
    (a, b), (c, d) = (p[0][:2], p[-1][:2]), (q[0][:2], q[-1][:2])
    n = math.dist(a, b)
    u = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
    if any(abs(-(z[0] - a[0]) * u[1] + (z[1] - a[1]) * u[0]) > 0.005 for z in (c, d)):
        return False
    s = sorted((z[0] - a[0]) * u[0] + (z[1] - a[1]) * u[1] for z in (c, d))
    return max(s[0] - n, -s[1]) <= EMENDA_VIGA


def _extremos(pontos, linha) -> tuple:
    a, b = linha[0], linha[-1]
    c = math.dist(a[:2], b[:2])
    u = ((b[0] - a[0]) / c, (b[1] - a[1]) / c)
    pontos = sorted(pontos, key=lambda q: q[0] * u[0] + q[1] * u[1])
    return tuple(pontos[0]), tuple(pontos[-1])


def _cruzamento(r, s):
    """Onde as duas retas se cruzam; None nas paralelas."""
    (a, b), (c, d) = r, s
    u, v = (b[0] - a[0], b[1] - a[1]), (d[0] - c[0], d[1] - c[1])
    det = u[0] * v[1] - u[1] * v[0]
    if abs(det) <= 1e-3 * math.hypot(*u) * math.hypot(*v):
        return None
    t = ((c[0] - a[0]) * v[1] - (c[1] - a[1]) * v[0]) / det
    return a[0] + t * u[0], a[1] + t * u[1]


def tekla_para_edificio(dados: dict, nome: str = "") -> tuple[Edificio, list[str]]:
    """O edifício novo e os avisos do que mudou ou ficou de fora. ValueError quando não há o que trazer."""
    r = ler_modelo(dados, nome)
    r.e.ponte_tekla = guardar({}, pecas_ligadas(r, r.origem))
    if ligadas := {g: receber_componentes.registro(c.ligacao.id, c.ligacao) for g, c in r.componentes.items() if c.ligacao is not None}:
        r.e.ponte_tekla["componentes"] = ligadas
    return r.e, r.avisos


def pecas_ligadas(r: _Leitura, elementos) -> dict[str, dict]:
    """As peças do Tekla destes elementos lidos, para o edifício reconhecê-las depois (TK.2b)."""
    onde = {x.id: pav.id for pav in r.e.pavimentos for x in (*pav.vigas, *pav.lajes, *pav.sapatas, *pav.blocos, *pav.tubuloes, *pav.vigas_alavanca,
                                                         *pav.escadas)}
    donos: dict[str, tuple[list, dict]] = {}
    for i in elementos:
        for p in r.origem[i]:
            if p.dados.get("guid"):
                donos.setdefault(p.dados["guid"], ([], p.dados))[0].append(f"{i}:{onde.get(i, '')}:1")
    return {g: ligada(ids, d) for g, (ids, d) in donos.items()}


def ler_modelo(dados: dict, nome: str = "", pecas: dict | None = None, fundacoes: dict[str, str] | None = None,
               chapas=(), ligacoes=(), componentes=()) -> _Leitura:
    """A leitura inteira: o edifício (`e`), os avisos e as peças do Tekla de cada elemento (`origem`). `pecas`: as que o edifício aberto já
    conhece (`vinculo.pecas_do_modelo`); `fundacoes` {id: tipo}: as dele, que seguem fundações mesmo longe do pilar; `chapas`: as dele, cada uma com
    True se é de uma ligação, `ligacoes`, as ligações dele, e `componentes`, os GUIDs dos componentes que são ligações dele."""
    if dados.get("formato") != "estructo-tekla":
        raise ValueError("o arquivo não é uma leitura do Tekla")
    dados = identificar(dados, pecas or {})
    for p in dados["pecas"]:
        ids = [chave_da_peca(v)[0] for v in p.get("vinculo") or ()]
        f = next((fundacoes[i] for i in ids if i in fundacoes), "") if fundacoes else ""
        if f or p.get("tipo_alheio") in receber_fundacoes.TIPOS:
            p["fundacao"] = f or receber_fundacoes.TIPOS[p["tipo_alheio"]]
    modelo = str((dados.get("tekla") or {}).get("modelo") or "").removesuffix(".db1")
    r = _Leitura(dados, nome or modelo or "Modelo do Tekla")
    if not (r.pilares or r.vigas or r.lajes or r.barras or r.helicoidais):
        raise ValueError("o modelo aberto no Tekla não tem pilares, vigas, lajes nem barras")
    r.materiais()
    r.niveis()
    r.montar_pilares()
    receber_fundacoes.montar(r)
    r.montar_vigas()
    r.montar_lajes()
    r.montar_escadas()
    r.montar_barras()
    receber_ligacoes.montar(r, chapas, ligacoes, componentes)
    r.eixos()
    r.fechar()
    return r
