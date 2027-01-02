"""IFC.1: as peças de concreto lidas do IFC viram pavimentos, pilares, vigas, lajes e fundações do Estructo. Sem Qt.

A ordem é a do lançamento: os níveis, os pilares (os lances empilhados viram um pilar só), as vigas (os pedaços alinhados viram uma viga só,
com o eixo até o centro do pilar ou o eixo da viga que a recebe), as lajes (o contorno vai da face para o eixo das vigas) e as fundações.
"""
from __future__ import annotations

import itertools
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from functools import cached_property

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import linemerge, polygonize, unary_union

from estructo.bim import edificio_ifc_geometria as gm
from estructo.bim.edificio_ifc_leitura import (
    CALICE,
    CAPA_LAJE,
    CAPA_VIGA,
    CONCRETO,
    CONSOLO,
    CONTENCAO,
    ESCADA,
    ESTACA,
    FORA,
    FUNDACAO,
    LAJE,
    PAREDE,
    PATAMAR,
    PILAR,
    RAMPA,
    VIGA,
    ArquivoLido,
    Peca,
)
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el
from estructo.modelo.contorno_lajes import posicao_do_titulo

NO_NIVEL = 0.35             # m: até onde o topo da peça e a cota do pavimento são o mesmo nível
EMENDA = 0.80               # m: o maior vão entre os lances empilhados (a altura da viga, quando o arquivo para o pilar embaixo dela)
FORA_DA_ALTURA = 0.10       # m: folga na altura para uma viga ainda apoiar na outra
ENCONTRO = 0.12             # m: da ponta da viga à face em que ela chega
VAO_NO_PILAR = 2.0          # m: o maior pedaço de eixo escondido num pilar ou numa viga
PONTA_MINIMA = 0.02         # m
PEDACO = 0.25               # m: a sobra que o arquivo deixa no cruzamento de duas vigas
FURO_MINIMO = 0.02          # m²
GRADE = 1e-4                # m
CHEIA = 0.97                # a seção que ocupa menos que isto do retângulo que a envolve não é retangular
DEGRAUS = 4                 # trechos em que a viga de altura variável é lançada
SEM_ELEMENTO = {CONSOLO: "consolo de edifício que não é pré-moldado", CAPA_LAJE: "capa de laje sem painel", CAPA_VIGA: "capa sem viga pré-moldada",
                CALICE: "cálice de edifício que não é pré-moldado", LAJE: "em cima das vigas ou na mesma área de outra laje"}
NAO_RETANGULAR = "vigas que no arquivo não são retangulares, lançadas com o retângulo que as envolve; acerte a largura e a altura"
VARIAVEL = f"vigas de altura ou largura variável, lançadas em {DEGRAUS} trechos de medida média"
VOLUME = 0.03               # a diferença de volume que dá aviso
OUTRO_VOLUME = "vigas com mais de 3 % de diferença de volume para o arquivo; confira a seção e os recortes"
RECORTE_LOCAL = "vigas com recorte embaixo da ponta (dente ou encontro com outra peça), lançadas sem ele"
RECORTE_EM_CIMA = "vigas pré-moldadas com recorte por cima na ponta, lançadas sem ele"
COM_FURO = "vigas com furo na alma no arquivo, lançadas sem ele"
JANELA = "paredes com janela, vão ou verga, lançadas com a seção da meia altura"
OUTRA_COTA = "vigas com o topo em outra altura no arquivo; confira o rebaixo e a inclinação"
PILAR_VAZADO = "pilares ou núcleos vazados no arquivo, lançados maciços, com mais peso e mais rigidez do que têm"
PILAR_VARIAVEL = "pilares ou paredes em que a seção muda ao longo da altura, lançados com a do meio"
COM_ABERTURA = "paredes com abertura, lançadas com um pilar em cada lado dela; lance a viga de cima"
_NOME_CURTO = re.compile(r"^[A-Za-zÀ-ÿ]{1,5}[-. ]?\d{1,4}[A-Za-z]?$")


@dataclass
class Relatorio:
    """O que entrou e o que ficou de fora."""
    criados: Counter = field(default_factory=Counter)                  # (tipo, sistema) → quantos
    fora: Counter = field(default_factory=Counter)                     # (classe, motivo) → quantas peças
    nomes_de_fora: dict = field(default_factory=lambda: defaultdict(list))
    avisos: list[str] = field(default_factory=list)
    lidas: Counter = field(default_factory=Counter)                    # (papel, sistema) → peças do arquivo

    contadas: set = field(default_factory=set)                         # o GUID de cada peça que entrou ou que já está em `fora`
    diferentes: dict = field(default_factory=lambda: defaultdict(list))   # aviso → elementos que entraram diferentes do arquivo

    def usar(self, *pecas: Peca) -> None:
        self.contadas.update(p.guid for p in pecas)

    def fechar(self, pecas) -> None:
        """A conta peça por peça: o que não entrou em nenhum elemento nem foi deixado com motivo aparece aqui."""
        for p in pecas:
            if p.guid not in self.contadas:
                self.deixar(p, SEM_ELEMENTO.get(p.papel, "não entrou em nenhum elemento"))
        for texto, nomes in self.diferentes.items():
            self.avisos.append(f"{texto}: {', '.join(nomes[:12])}{f' e mais {len(nomes) - 12}' if len(nomes) > 12 else ''}")

    def deixar(self, peca: Peca, motivo: str) -> None:
        if peca.guid in self.contadas:
            return
        self.contadas.add(peca.guid)
        self.fora[(peca.classe, motivo)] += 1
        nomes = self.nomes_de_fora[(peca.classe, motivo)]
        if peca.nome and peca.nome not in nomes and len(nomes) < 8:
            nomes.append(peca.nome)


@dataclass
class _Lance:
    peca: Peca
    z0: float
    z1: float
    secao: gm.Secao
    area: Polygon
    pe: tuple[float, float]                       # centro do corte perto do pé e perto do topo
    topo: tuple[float, float]


@dataclass
class _Reta:
    """Pedaços de viga alinhados."""
    trechos: list[gm.Trecho]
    pecas: list[Peca]
    curva: list | None = None                     # o eixo da viga curva ou quebrada num corpo só
    dividida: bool = False                        # parte de um corpo que muda de inclinação

    @property
    def a(self):
        return self.trechos[0].a

    @property
    def b(self):
        return self.trechos[-1].b


class Montagem:
    def __init__(self, lido: ArquivoLido, edificio: Edificio, relatorio: Relatorio) -> None:
        self.lido, self.e, self.relatorio = lido, edificio, relatorio
        self.concreto = [p for p in lido.pecas if p.sistema == CONCRETO and p.papel != FORA]
        self.planta_do_arquivo: dict[str, Pavimento] = {}
        self.lances_de: dict[str, list[_Lance]] = {}
        self.de_viga: dict[str, _Reta] = {}
        self.tabela_de_cargas, self.sem_parcelas = {}, {}        # código → (permanente, variável), kN/m²
        self.criterios: list = []                                  # os do projeto; vazio = os valores do programa
        self._secoes: dict[str, list] = {}
        self.pontas_livres: list[tuple] = []
        # IFC.2: escadas, rampas e contenções
        self.outro_papel: dict[str, str] = {}                      # GUID → o papel que a geometria deu à peça
        self.lances_lidos, self.rampas_lidas, self.patamares_lidos = [], [], []
        self.vigas_de_patamar: list[Peca] = []
        self.vigas_de_rampa: dict[str, float] = {}                 # GUID da viga inclinada ao lado de uma rampa → a cota em que a rampa chega
        self.faixas_de_chegada: list = []
        self.rampas_lancadas: list[tuple] = []                     # (pavimento, laje) das que não têm vigas nos lados
        self.muros_de: dict[str, list[tuple]] = {}                 # id do pavimento → (muro, linha do meio do fuste, espessura em cima)
        self.pecas_da_laje: dict[str, list] = defaultdict(list)        # id do pavimento → (laje, peças do arquivo)

    def criterios_de_enchimento(self, tipo: str):
        from estructo.modelo.enchimentos import criterios_do_tipo
        from estructo.modelo.pre_moldado import _criterio
        return criterios_do_tipo(tipo, lambda chave: _criterio(chave, self.e, self.criterios))

    @staticmethod
    def sem_zero(x: float) -> float:
        return _zero(round(float(x), 3))

    def do_papel(self, *papeis) -> list[Peca]:
        return [p for p in self.concreto if self.outro_papel.get(p.guid, p.papel) in papeis]

    @staticmethod
    def nome_curto(nome: str) -> bool:
        return bool(_NOME_CURTO.match(nome or ""))

    def preparar(self) -> None:
        """As contenções, as escadas e as rampas são lidas antes dos níveis: o patamar e a viga dele, a meia altura, não fazem pavimento."""
        from estructo.bim import edificio_ifc_escadas, edificio_ifc_muros
        edificio_ifc_muros.preparar(self)
        edificio_ifc_escadas.preparar(self)

    def muros(self) -> None:
        from estructo.bim import edificio_ifc_muros
        edificio_ifc_muros.criar(self)

    def escadas(self) -> None:
        """Os lances, os patamares e as rampas, depois das vigas e das lajes em que apoiam."""
        from estructo.bim import edificio_ifc_escadas, edificio_ifc_muros
        edificio_ifc_escadas.criar(self)
        edificio_ifc_muros.integrar(self)

    def linhas_dos_muros(self, pav: Pavimento, z: float) -> list[tuple[LineString, float]]:
        """(linha do meio do fuste, espessura) dos muros com o topo na cota z da planta."""
        return [(linha, t) for muro, linha, t in self.muros_de.get(pav.id, ()) if abs(pav.cota - muro.dfs - z) <= NO_NIVEL]

    # --- níveis ---------------------------------------------------------------------------------------------------------------
    def niveis(self) -> None:
        """Os pavimentos do arquivo que têm peça, na cota do topo das vigas e lajes deles; onde falta pavimento, um nível novo."""
        from estructo.tqs.edificio_pasta import tipo_da_planta
        topos = [(p.z[1], p) for p in self.do_papel(VIGA, LAJE)]
        cotas: dict[str, float] = {}
        # o andar que só tem escada, rampa ou patamar não é pavimento
        usadas = {p.planta for p in self.concreto if self.outro_papel.get(p.guid, p.papel) not in (ESCADA, RAMPA, PATAMAR, "viga de patamar")}
        for nome, z in self.lido.plantas:
            if nome in usadas and nome not in cotas:
                cotas[nome] = z if self.lido.do_tqs else _mais_comum([t for t, p in topos if p.planta == nome and abs(t - z) <= NO_NIVEL], z)
        nomes = {round(z, 3): n for n, z in cotas.items()}
        if not self.lido.do_tqs:
            soltos = [t for t, p in topos if all(abs(t - z) > 1.0 for z in nomes) and _topo_plano(p) and not _em_cima_do_telhado(p, t, self.inclinadas)]
            for z in _grupos(soltos, 0.60):
                nomes.setdefault(round(z, 3), "")
        pes = _grupos(_pes_das_pilhas(self.do_papel(PILAR, PAREDE)), 0.60)
        if not pes:                                               # só há contenção embaixo
            pes = _grupos([p.z[0] for p in self.do_papel(CONTENCAO)], 0.60)
        fundo = [p.z[1] for p in self.do_papel(FUNDACAO)]
        ha_vigas = lambda z: any(abs(t - z) <= NO_NIVEL for t, _p in topos)
        base = _mais_comum(fundo, None) if fundo else (pes[0] if pes else None)
        if self.lido.do_tqs and nomes and {p.planta for p in self.do_papel(FUNDACAO)} & {nomes[min(nomes)]}:
            base = None                                          # a planta de fundação do arquivo; a sapata desce do cálice ou do rebaixo
        if base is not None and (not nomes or min(nomes) > base + 0.30 or ha_vigas(min(nomes)) and not self.lido.do_tqs and base < min(nomes) - 0.05):
            do_arquivo = next((n for n, z in self.lido.plantas if abs(z - base) < 0.05 and n and n not in nomes.values()), None)
            nomes[round(base, 3)] = do_arquivo or ("Fundação" if "Fundação" not in nomes.values() else "Topo das fundações")
            if not fundo:                                         # o pilar que nasce mais em cima, ainda abaixo do primeiro piso
                piso = min((z for z in nomes if z > base + 0.01), default=base)
                nomes |= {round(z, 3): "" for z in pes[1:] if base + 1.0 < z < piso - 1.0}
        if not nomes:
            nomes[0.0] = "Fundação"
        cotas_em_ordem = sorted(nomes)
        if len(cotas_em_ordem) == 1 and ha_vigas(cotas_em_ordem[0]):                     # só um piso: a fundação um metro abaixo
            nomes[round(cotas_em_ordem[0] - 1.0, 3)] = "Fundação"
            cotas_em_ordem = sorted(nomes)
        topo = max(self._topos_dos_pilares(), default=None)
        if topo is not None and topo > cotas_em_ordem[-1] + 1.0:                          # o pilar passa do último nível
            nomes[round(topo, 3)] = "Topo dos pilares"
            cotas_em_ordem = sorted(nomes)
        vistos: Counter = Counter()
        for k, z in enumerate(cotas_em_ordem):
            nome = nomes[z] or f"Nível {k}"
            vistos[nome] += 1
            nome = nome if vistos[nome] == 1 else f"{nome} {vistos[nome]}"
            tipo = "Fundação" if k == 0 else tipo_da_planta(nome)
            self.e.pavimentos.append(Pavimento(nome, z, round(z - cotas_em_ordem[k - 1], 4) if k else 0.0, tipo if k == 0 or tipo != "Fundação" else "Outro"))
        from estructo.modelo import problemas_ordem_pavimentos
        for k, _motivo in problemas_ordem_pavimentos(self.e):
            self.e.pavimentos[k].tipo = "Outro"
        por_cota = {p.cota: p for p in self.e.pavimentos}
        self.planta_do_arquivo = {n: por_cota[round(z, 3)] for n, z in cotas.items() if round(z, 3) in por_cota}

    @cached_property
    def inclinadas(self) -> list[tuple]:
        """(sombra com folga, topo mais baixo, topo mais alto) de cada viga inclinada."""
        saida = []
        for p in self.do_papel(VIGA):
            if p.pre and self.lido.do_tqs or (q := gm.plano_de_cima(p.vertices, p.triangulos)) is not None and math.hypot(*q[:2]) <= 0.02:
                continue
            sombra = _sombra(p, None).buffer(ENCONTRO)
            trechos = gm.trechos_da_viga(p.vertices, p.triangulos)
            if trechos:
                topos = [z for t in trechos for z in (t.topo_a, t.topo_b)]
                saida.append((sombra, min(topos), max(topos)))
        return saida

    def _topos_dos_pilares(self) -> list[float]:
        """O topo de cada pilar. Os que sustentam as mesmas vigas inclinadas (o telhado de uma ou de duas águas) contam pelo mais baixo deles: o
        telhado fica num pavimento só, e o desnível do topo de cada pilar leva até a viga."""
        pilares = [(p, _sombra(p, None)) for p in self.do_papel(PILAR, PAREDE)]
        inclinadas = [s for s, _z0, _z1 in self.inclinadas]
        if not inclinadas:
            return [p.z[1] for p, _s in pilares]
        topos: dict[int, list[float]] = defaultdict(list)
        soltos = []
        planas = []                                                  # a cumeeira e os beirais em que as inclinadas chegam levam aos pilares deles
        for p in self.do_papel(VIGA):
            s = _sombra(p, None).buffer(ENCONTRO)
            altos = [z1 for v, z0, z1 in self.inclinadas if z0 - 0.15 < p.z[1] < z1 + 0.15 and s.intersects(v)]
            if altos:
                planas.append((s, max(altos) + 0.15))
        do_telhado = [s for p, s in pilares if any(s.intersects(v) for v in inclinadas) or any(p.z[1] < z and s.intersects(v) for v, z in planas)]
        telhados = gm._poligonos(unary_union([*inclinadas, *[s for s, _z in planas], *do_telhado]))
        for p, s in pilares:
            k = next((k for k, t in enumerate(telhados) if t.intersects(s)), None) if any(s is q for q in do_telhado) else None
            (soltos if k is None else topos[k]).append((p.z[1], s))
        for lista in topos.values():                                  # só o lance de cima de cada pilar
            de_cima = [z for z, s in lista if not any(w > z + 0.05 and s.intersection(r).area > 0.3 * s.area for w, r in lista)]
            soltos.append((min(de_cima), None))
        return [z for z, _s in soltos]

    def niveis_existentes(self) -> None:
        """Os pavimentos já estão no edifício, lançados pela estrutura metálica."""
        for nome, z in self.lido.plantas:
            perto = min(self.e.pavimentos, key=lambda p: abs(p.cota - z))
            if abs(perto.cota - z) <= NO_NIVEL:
                self.planta_do_arquivo[nome] = perto

    def nivel_de(self, peca: Peca, topo: float) -> Pavimento:
        """O pavimento da viga ou da laje: o do arquivo, se o topo dela está perto dele; senão, o de cota mais próxima."""
        do_arquivo = self.planta_do_arquivo.get(peca.planta)
        if do_arquivo is not None and (self.lido.do_tqs or abs(do_arquivo.cota - topo) <= 1.0):
            return do_arquivo
        return min(self.e.pavimentos, key=lambda p: abs(p.cota - topo))

    # --- pilares --------------------------------------------------------------------------------------------------------------
    def pilares(self) -> None:
        lances = []
        for p in self.do_papel(PILAR, PAREDE):
            lances += self._lances(p)
        pilhas: list[list[_Lance]] = []
        for x in sorted(lances, key=lambda x: (x.z0, x.z1)):
            melhor = None
            for pilha in pilhas:
                u = pilha[-1]
                if -0.05 <= x.z0 - u.z1 <= EMENDA and x.z1 > u.z1 and math.dist(x.pe, u.topo) < 1.5:
                    comum = x.area.intersection(u.area).area / min(x.area.area, u.area.area)
                    if comum > 0.5 and (melhor is None or comum > melhor[0]):
                        melhor = comum, pilha
            if melhor:
                melhor[1].append(x)
            else:
                pilhas.append([x])
        pilhas.sort(key=lambda q: (_natural(q[0].peca.nome), q[0].peca.numero, q[0].pe))
        nomes = _nomes([(q[0].peca.nome, q[0].peca.numero) for q in pilhas], "P")
        usados = {p.nome for p in self.e.pilares}                       # os de aço, lançados antes
        for pilha, (nome, titulo) in zip(pilhas, nomes):
            while nome in usados:
                nome += "C"
            usados.add(nome)
            self._pilar(pilha, nome, titulo)

    def _lances(self, p: Peca) -> list[_Lance]:
        """Um lance por peça; a parede com porta ou janela, um de cada lado da abertura."""
        z0, z1 = p.z
        if z1 - z0 < 0.05:
            self.relatorio.deixar(p, "pilar sem altura")
            return []
        meio = gm.corte(p.vertices, p.triangulos, 2, (z0 + z1) / 2)
        partes = [q for q in gm._poligonos(gm.limpo(meio)) if q.area > 0.005] if not meio.is_empty else []
        if len(partes) > 1:
            return [x for q in partes if (x := self._lance(p, z0, z1, q, False)) is not None]
        x = self._lance(p, z0, z1, meio, True)
        if x is None:
            self.relatorio.deixar(p, "a seção do pilar não fecha no meio da altura")
            return []
        return [x]

    def _lance(self, p: Peca, z0: float, z1: float, meio, so: bool) -> _Lance | None:
        secao = gm.secao_do_pilar(meio) if not meio.is_empty else None
        if secao is None or secao.b <= 0.03 or secao.h <= 0.03:
            return None
        pontas = []
        for z in (z0 + 0.05 * (z1 - z0), z1 - 0.05 * (z1 - z0)):
            c = gm.corte(p.vertices, p.triangulos, 2, z)
            s = gm.secao_do_pilar(c) if so and not c.is_empty else None
            pontas.append(s.centro if s is not None and abs(s.b - secao.b) < 0.02 and abs(s.h - secao.h) < 0.02 else secao.centro)
        d = np.subtract(pontas[1], pontas[0])
        anda = float(np.hypot(*d)) > 0.02
        d = d / 0.9 if anda else d * 0.0
        pe = (secao.centro[0] - d[0] / 2, secao.centro[1] - d[1] / 2)
        topo = (secao.centro[0] + d[0] / 2, secao.centro[1] + d[1] / 2)
        from shapely.affinity import translate
        area = gm.limpo(meio)
        return _Lance(p, z0, z1, secao, area if not anda else translate(area, d[0] / 2, d[1] / 2), pe, topo)

    def _pilar(self, pilha: list[_Lance], nome: str, titulo: str) -> None:
        cotas = [p.cota for p in self.e.pavimentos]
        z0, z1 = pilha[0].z0, pilha[-1].z1
        nasce = max((k for k, z in enumerate(cotas) if z <= z0 + NO_NIVEL), default=0)
        nasce = max(nasce, self._nasce_na_viga(pilha[0]))
        morre = min(range(len(cotas)), key=lambda k: abs(cotas[k] - z1))
        if cotas[morre] < z1 - 1.0 and morre + 1 < len(cotas):
            morre += 1
        if morre <= nasce:
            if nasce + 1 < len(cotas) and z1 > cotas[nasce] + 0.10:
                morre = nasce + 1
            elif nasce > 0 and z1 <= cotas[nasce] + 0.10:
                nasce, morre = nasce - 1, nasce
            else:
                for x in pilha:
                    self.relatorio.deixar(x.peca, "pilar todo abaixo do primeiro nível")
                return
        da_planta = []
        for k in range(nasce + 1, morre + 1):
            meio = (cotas[k - 1] + cotas[k]) / 2
            da_planta.append(min(pilha, key=lambda x: max(x.z0 - meio, meio - x.z1, 0.0)))
        p = el.Pilar(nome=nome, titulo_tqs=titulo, x=round(float(da_planta[0].pe[0]), 4), y=round(float(da_planta[0].pe[1]), 4))
        p.nasce_pavimento_id, p.morre_pavimento_id = self.e.pavimentos[nasce].id, self.e.pavimentos[morre].id
        self._secoes_do_pilar(p, da_planta, [self.e.pavimentos[k].id for k in range(nasce + 1, morre + 1)])
        anda = np.subtract(da_planta[-1].topo, da_planta[0].pe)
        if any(math.dist(x.pe, x.topo) > 0.02 for x in da_planta):
            p.inclinado, p.topo_dx, p.topo_dy = True, round(float(anda[0]), 4), round(float(anda[1]), 4)
        p.desnivel_topo = _zero(round(cotas[morre] - z1, 3))
        if nasce > 0:
            p.nasce_em = el.APOIOS_PILAR[0]                       # acertado depois das vigas e das lajes (`apoio_dos_pilares`)
        p.moldada_no_local = not any(x.peca.pre for x in pilha)
        embutido = next((x.peca.medidas["Altura_da_fundacao"] for x in pilha if x.peca.medidas.get("Altura_da_fundacao")), None)
        if embutido:
            p.altura_fundacao = round(embutido, 3)
        elif z0 < cotas[nasce] - 0.01:
            p.rebaixo_base = round(cotas[nasce] - z0, 3)
        el.sincronizar_lances(self.e, p)
        self.relatorio.usar(*(x.peca for x in pilha))
        for motivo in {m for x in pilha if (m := _diferenca_do_pilar(x))}:
            self.relatorio.diferentes[motivo].append(nome)
        self.e.pilares.append(p)
        self.lances_de[p.id] = pilha
        self.relatorio.criados[("Pilar", CONCRETO)] += 1

    def _nasce_na_viga(self, x: _Lance) -> int:
        """O pilar que o arquivo começa no fundo da viga de transição nasce no nível dela; 0 quando não há viga no pé dele."""
        pe = Point(x.pe)
        if any(p.z[1] > x.z0 - 0.30 and p.z[0] < x.z0 and _sombra(p, x.area).contains(pe) for p in self.do_papel(FUNDACAO)):
            return 0
        perto = x.area.buffer(0.02)                            # o arquivo recorta a viga no pilar: basta encostar nele
        niveis = [self.nivel_de(p, p.z[1]) for p in self.do_papel(VIGA)
                  if p.z[0] - 0.05 <= x.z0 < p.z[1] - 0.05 and not _sombra(p, perto).intersection(perto).is_empty]
        return max((self.e.pavimentos.index(n) for n in niveis if n.cota < x.z1 - 1.0), default=0)

    def _secoes_do_pilar(self, p, lances: list[_Lance], plantas: list[str]) -> None:
        """A seção de cada planta. Com a mesma forma e o mesmo ponto de inserção em todas, as medidas; senão, o polígono do arquivo."""
        s0 = lances[0].secao
        p.forma, p.angulo, p.canto_abas = s0.forma, round(s0.angulo, 6), s0.canto
        reto = all(math.dist(x.pe, x.topo) <= 0.02 for x in lances)
        iguais = all(x.secao.forma == s0.forma and x.secao.canto == s0.canto and abs(x.secao.angulo - s0.angulo) < 2e-3 for x in lances)
        if iguais and s0.forma != "Poligonal":
            p.lances = [el.LancePilar(i, x.secao.b, x.secao.h) for i, x in zip(plantas, lances)]
            if s0.abas:
                for lc, x in zip(p.lances, lances):
                    el.definir_abas(p, lc, x.secao.abas)
            if not reto or all(math.dist(x.secao.centro, s0.centro) < 0.006 for x in lances):
                return
            if s0.forma == "Retangular" and self._pelo_canto(p, lances):
                return
        p.forma, p.angulo, p.canto_abas = "Poligonal", 0.0, "Canto 1"
        p.lances = []
        for i, x in zip(plantas, lances):
            pontos = x.secao.poligono or [tuple(q) for q in gm.multi(x.area).geoms[0].exterior.coords[:-1]]
            caixa = Polygon(pontos).bounds
            p.lances.append(el.LancePilar(i, round(caixa[2] - caixa[0], 4), round(caixa[3] - caixa[1], 4),
                                          poligono=[(round(u - p.x, 4), round(v - p.y, 4)) for u, v in pontos]))

    def _pelo_canto(self, p, lances) -> bool:
        """A seção que muda de tamanho com um canto parado: o ponto de inserção é esse canto."""
        from estructo.geometria.solidos import _CANTOS
        c, s = math.cos(p.angulo), math.sin(p.angulo)
        for canto in el.INSERCOES_PILAR[1:]:
            fx, fy = _CANTOS[canto]
            pontos = [(x.secao.centro[0] + fx * x.secao.b * c - fy * x.secao.h * s, x.secao.centro[1] + fx * x.secao.b * s + fy * x.secao.h * c)
                      for x in lances]
            if all(math.dist(q, pontos[0]) < 0.006 for q in pontos):
                p.insercao, p.x, p.y = canto, round(float(pontos[0][0]), 4), round(float(pontos[0][1]), 4)
                return True
        return False

    def secoes_no_nivel(self, pav: Pavimento) -> list[Polygon]:
        if pav.id not in self._secoes:
            from estructo.modelo.contorno_lajes import secoes_dos_pilares
            # a laje e as vigas param no lance de baixo, que pode ser maior que o de cima
            de_baixo = [x.area for pilha in self.lances_de.values() for x in pilha if x.z0 < pav.cota - 0.10 and pav.cota - EMENDA <= x.z1 <= pav.cota + NO_NIVEL]
            secoes = [Polygon(c) for c in secoes_dos_pilares(self.e, pav.id) if len(c) >= 3]
            self._secoes[pav.id] = [s.union(max(q, key=lambda a: a.area)) if (q := [a for a in de_baixo if a.intersects(s) and a.area > 1.001 * s.area]) else s
                                    for s in secoes]
        return self._secoes[pav.id]

    # --- vigas ----------------------------------------------------------------------------------------------------------------
    def vigas(self) -> None:
        from estructo.bim.edificio_ifc_escadas import chegada
        por_planta: dict[str, list[_Reta]] = defaultdict(list)
        for pecas in self._vigas_por_titulo().values():
            for reta in (q for r in self._retas(pecas) for q in _por_inclinacao(r)):
                topo = max(max(t.topo_a, t.topo_b) for t in reta.trechos)
                da_rampa = self.vigas_de_rampa.get(reta.pecas[0].guid)
                por_planta[(self.nivel_de(reta.pecas[0], topo) if da_rampa is None else chegada(self, da_rampa)).id].append(reta)
        for pav in self.e.pavimentos:
            retas = []
            for r in por_planta.get(pav.id, []):
                if math.dist(r.a, r.b) < PEDACO and not r.pecas[0].pre and self._no_encontro(r, por_planta[pav.id]):
                    for p in r.pecas:
                        self.relatorio.deixar(p, "pedaço do encontro de duas vigas")
                else:
                    retas.append(r)
            if not self.lido.do_tqs:
                retas = self._alinhadas(pav, retas)
            retas.sort(key=lambda r: (_natural(r.pecas[0].nome), r.pecas[0].numero, r.a))
            nomes = _nomes([(r.pecas[0].nome, r.pecas[0].numero) for r in retas], "V")
            for reta, (nome, titulo) in zip(retas, nomes):
                v = self._viga(pav, reta, nome, titulo)
                self.relatorio.usar(*reta.pecas)
                self._conferir_secao(pav, v, reta)
                pav.vigas.append(v)
                self.de_viga[v.id] = reta
                self.relatorio.criados[("Viga", CONCRETO)] += 1
            self._pontas(pav)
        for pav, v, i, p, longe in self.pontas_livres:
            if onde := self._encosta_em_outro(p, v, i, pav):
                self.relatorio.diferentes["vigas com a ponta numa peça de outro pavimento; ligue as duas"].append(f"{pav.nome} {v.nome} ({onde})")
            elif longe:
                self.relatorio.diferentes["vigas com a ponta acima ou abaixo da viga que cruza ali, sem apoio nela; confira"].append(
                    f"{pav.nome} {v.nome} ({longe})")

    def _conferir_secao(self, pav: Pavimento, v, reta: _Reta) -> None:
        """A seção que não é retangular, ou que varia, entra com aviso; a da peça pré-moldada, pelas formas do programa."""
        onde = f"{pav.nome} {v.nome}"
        if not reta.curva and any(gm.tem_furo(p.vertices, p.triangulos, reta.trechos[0].direcao) for p in reta.pecas):
            self.relatorio.diferentes[COM_FURO].append(onde)
        if reta.pecas[0].pre:
            from estructo.bim.edificio_ifc_pre import secao_da_peca, volume_da_peca
            corpo = max(reta.trechos, key=lambda t: t.comprimento)
            if not reta.curva and max(abs(_inclinacao(t) - _inclinacao(corpo)) for t in reta.trechos) > 0.01:
                self.relatorio.diferentes["vigas pré-moldadas quebradas em altura, lançadas retas"].append(onde)
            conhecida = secao_da_peca(v, reta.trechos, corpo)
            if abs(corpo.topo_a - corpo.topo_b) < 0.02 and any(max(t.topo_a, t.topo_b) < corpo.topo_a - 0.02 for t in reta.trechos):
                self.relatorio.diferentes[RECORTE_EM_CIMA].append(onde)
            do_arquivo = sum(gm.volume(p.vertices, p.triangulos) for p in reta.pecas)
            if not conhecida:
                self.relatorio.diferentes[NAO_RETANGULAR].append(onde)
            elif abs(volume_da_peca(v, sum(t.comprimento for t in reta.trechos)) - do_arquivo) > VOLUME * do_arquivo:
                self.relatorio.diferentes[OUTRO_VOLUME].append(onde)
            return
        if not self.lido.do_tqs and not reta.curva and any(_com_dente(gm.trechos_da_viga(p.vertices, p.triangulos)) for p in reta.pecas):
            self.relatorio.diferentes[RECORTE_LOCAL].append(onde)
        if not _topo_confere(pav, v, reta):
            self.relatorio.diferentes[OUTRA_COTA].append(onde)
        if any(t.altura_b is not None or t.largura_b is not None for t in reta.trechos):
            self.relatorio.diferentes[VARIAVEL].append(onde)
        if any(p.medidas.get("Largura") and p.medidas.get("Altura") for p in reta.pecas):
            return                                                  # as medidas são as do arquivo; o corte só tem o recorte do bloco ou do pilar
        total = sum(t.comprimento for t in reta.trechos)
        if sum(t.comprimento * gm.cheia(t) for t in reta.trechos) < CHEIA * total:
            self.relatorio.diferentes[NAO_RETANGULAR].append(onde)
        elif reta.dividida:
            self.relatorio.diferentes["vigas que mudam de inclinação num corpo só, divididas na quebra; confira o apoio dela"].append(onde)
        elif not reta.curva:
            lancado = sum(t.comprimento * t.largura * t.altura for t in reta.trechos)
            do_arquivo = sum(gm.volume(p.vertices, p.triangulos) for p in reta.pecas)
            recortes = 0.30 * max(t.largura * t.altura for t in reta.trechos)                       # os das pontas, no pilar e na outra viga
            if abs(lancado - do_arquivo) > VOLUME * do_arquivo + recortes:
                self.relatorio.diferentes[OUTRO_VOLUME].append(onde)

    @staticmethod
    def _no_encontro(r: _Reta, retas: list[_Reta]) -> bool:
        """Se o pedaço está embaixo ou em cima de outra viga, que é o que sobra do corte entre as duas, ou é a lasca da própria viga no canto do
        pilar; a viga curta de verdade não está."""
        if r.pecas[0].nome and any(x.pecas[0].nome == r.pecas[0].nome and math.dist(x.a, x.b) > 4 * PEDACO for x in retas):
            return True
        faixa = lambda t: LineString([t.a, t.b]).buffer(t.largura / 2, cap_style="flat")
        dele = unary_union([faixa(t) for t in r.trechos])
        return any(faixa(t).intersection(dele).area > 0.5 * dele.area for x in retas if x is not r for t in x.trechos)

    def _vigas_por_titulo(self) -> dict:
        """No arquivo do TQS a viga vem aos pedaços, com o mesmo título na planta; nos outros, cada peça é uma."""
        grupos = defaultdict(list)
        for p in self.do_papel(VIGA):
            grupos[(p.planta, p.numero or p.nome) if self.lido.do_tqs else p.guid].append(p)
        return grupos

    def _retas(self, pecas: list[Peca]) -> list[_Reta]:
        """Os pedaços da viga reunidos em retas. O pedaço sem comprimento (o nó no pilar) só completa o vão entre os outros."""
        retas: list[_Reta] = []
        pontas: list[Peca] = []
        if len(pecas) == 1 and (curva := self._curva(pecas[0])) is not None:
            return [curva]
        for p in sorted(pecas, key=lambda p: -np.ptp(p.vertices[:, :2], axis=0).max()):
            trechos = self._trechos(p)
            dona = None
            if retas and _sem_medidas(p, self.lido.do_tqs) and (not trechos or sum(t.comprimento for t in trechos) < 3.0 * retas[0].trechos[0].largura):
                pontas.append(p)
                continue
            if retas and (not trechos or _curto(trechos, retas[0].trechos[0].largura)):           # o pedaço curto segue a direção da viga, e não a do lado maior dele
                trechos, dona = next(((t, r) for r in retas if (t := self._trechos(p, r)) and _alinhada(r, _Reta(t, [p]), _alcance(p, self.lido.do_tqs))),
                                     ([], None))
            if not trechos or retas and sum(t.comprimento for t in trechos) < 0.05 or retas and dona is None and _curto(trechos, retas[0].trechos[0].largura):
                pontas.append(p)
                continue
            x = _Reta(trechos, [p])
            dona = dona or next((r for r in retas if _alinhada(r, x, _alcance(p, self.lido.do_tqs))), None)
            if dona is None:
                retas.append(x)
            else:
                _juntar(dona, x)
        if not retas:
            for p in pecas:
                self.relatorio.deixar(p, "viga sem eixo na planta")
        andou = bool(retas)
        while andou:                                     # o dente depois do pedaço curto: só encosta quando o pedaço já entrou
            andou = False
            for p in [p for p in pontas if p.pre]:
                achado = next(((r, t) for r in retas if (t := self._trechos(p, r)) and _alinhada(r, _Reta(t, [p]), _alcance(p, self.lido.do_tqs))), None)
                if achado:
                    _juntar(achado[0], _Reta(achado[1], [p]))
                    pontas.remove(p)
                    andou = True
        for r in retas:                                  # o título da peça pré-moldada, e não o da viga que ela continua
            r.pecas.sort(key=lambda p: "Grupo_pre_moldado" not in p.medidas)
        for p in pontas:                                 # a ponta que avança sobre o apoio estica a reta
            if any(_esticar(r, p.vertices, vao) for vao in (0.05, 0.30) for r in retas if not p.pre):
                self.relatorio.usar(p)
            else:
                self.relatorio.deixar(p, "pedaço solto, com o nome de outra viga")
        return retas

    @staticmethod
    def _curva(p: Peca) -> _Reta | None:
        sombra = gm.projecao(p.vertices, p.triangulos)
        if sombra.is_empty or sombra.area > 0.9 * sombra.minimum_rotated_rectangle.area or (achado := gm.eixo_curvo(p.vertices, p.triangulos)) is None:
            return None
        eixo, largura = achado
        z0, z1 = p.z
        return _Reta([gm.Trecho(a, b, largura, z1, z1, z1 - z0) for a, b in itertools.pairwise(eixo)], [p], eixo)

    def _trechos(self, p: Peca, reta: _Reta | None = None) -> list[gm.Trecho]:
        """Os trechos da peça no eixo dela, sem os recortes das pontas, que são o encontro com o pilar ou com a outra viga e não mudança de
        seção. `reta`: na direção desta."""
        direcao = None if reta is None else tuple(np.subtract(reta.b, reta.a) / math.dist(reta.a, reta.b))
        trechos = gm.trechos_da_viga(p.vertices, p.triangulos, direcao)
        if not trechos or max(t.largura for t in trechos) < 0.04:
            return []
        if p.pre:
            return trechos
        cheia = max(t.largura for t in trechos if t.comprimento > 0.02) if any(t.comprimento > 0.02 for t in trechos) else max(t.largura for t in trechos)
        maior = max(t.comprimento for t in trechos)
        trecho_mesmo = lambda t: t.largura > 0.85 * cheia and t.comprimento > min(0.25 * maior, 0.30) or t.comprimento > max(0.60, 1.5 * cheia)
        principais = [t for t in trechos if trecho_mesmo(t)] or [max(trechos, key=lambda t: t.comprimento)]
        for i, q in ((0, trechos[0].a), (-1, trechos[-1].b)):
            t = principais[i]
            a, u = np.array(t.a), np.array(t.direcao)
            q = tuple(a + u * ((np.array(q) - a) @ u))
            if i == 0:
                t.a = q
            else:
                t.b = q
        b, h = p.medidas.get("Largura"), p.medidas.get("Altura")
        if b and h and len(principais) == 1 and abs(principais[0].largura - b) < 0.5 * b and abs(principais[0].altura - h) < 0.05:
            principais[0].largura, principais[0].altura = float(b), float(h)
        return [x for t in principais for x in _em_degraus(t)]

    def _alinhadas(self, pav: Pavimento, retas: list[_Reta]) -> list[_Reta]:
        """Nos arquivos que trazem um corpo por vão, os vãos seguidos de mesma largura no mesmo eixo são uma viga contínua."""
        pilares = unary_union([q.buffer(ENCONTRO) for q in self.secoes_no_nivel(pav)]) if self.e.pilares else Polygon()
        saida: list[_Reta] = []
        for x in sorted(retas, key=lambda r: (round(r.a[0], 2), round(r.a[1], 2))):
            dona = None
            for r in saida:
                if x.curva or r.curva or x.pecas[0].pre or r.pecas[0].pre or len(x.trechos) + len(r.trechos) > 40 or not _alinhada(r, x, VAO_NO_PILAR):
                    continue
                if abs(r.trechos[-1].largura - x.trechos[0].largura) > 0.011 or not _mesma_inclinacao(r, x):
                    continue
                vao = _vao(r, x)
                mesma = _NOME_CURTO.match(x.pecas[0].nome) and x.pecas[0].nome == r.pecas[0].nome          # cortada pela viga que a cruza
                if vao is None or vao.length < 0.02 or mesma or pilares.contains(vao):
                    dona = r
                    break
            if dona is None:
                saida.append(x)
            else:
                _juntar(dona, x)
        return saida

    def _viga(self, pav: Pavimento, reta: _Reta, nome: str, titulo: str):
        pre = reta.pecas[0].pre
        trechos = reta.trechos
        v = el.Viga(nome=nome, titulo_tqs=titulo, moldada_no_local=not pre)
        corpo = max(trechos, key=lambda t: t.comprimento)
        if pre:
            from estructo.bim.edificio_ifc_pre import dentes
            dentes(v, trechos, corpo)
            trechos = [gm.Trecho(reta.a, reta.b, corpo.largura, corpo.topo_a, corpo.topo_b, corpo.altura, corpo.secao)]
        else:
            trechos = _iguais(trechos)
            por_secao: Counter = Counter()
            for t in trechos:
                por_secao[_medidas(t)] += t.comprimento
            predominante = por_secao.most_common(1)[0][0]
            corpo = max((t for t in trechos if _medidas(t) == predominante), key=lambda t: t.comprimento)
        v.b, v.h = round(corpo.largura, 3), round(corpo.altura, 3)
        v.pontos = [trechos[0].a, *[_meio(x, y) for x, y in itertools.pairwise(trechos)], trechos[-1].b]
        if reta.curva:
            v.pontos = [(round(float(x), 4), round(float(y), 4)) for x, y in reta.curva]
            v.dfs = self.sem_zero(pav.cota - corpo.topo_a)
            return v
        v.pontos = [(round(float(x), 4), round(float(y), 4)) for x, y in _no_eixo(v.pontos, corpo)]
        v.dfs = _zero(round(pav.cota - max(corpo.topo_a, corpo.topo_b), 3))
        desnivel = trechos[-1].topo_b - trechos[0].topo_a
        if abs(desnivel) > 0.02 and len({_medidas(t)[:2] for t in trechos}) == 1 and abs(corpo.topo_b - corpo.topo_a) > 0.02:
            v.pontos = [v.pontos[0], v.pontos[-1]]
            v.dfs, v.dfs_fim = _zero(round(pav.cota - trechos[0].topo_a, 3)), _zero(round(pav.cota - trechos[-1].topo_b, 3))
            return v
        base = _medidas(corpo)
        for i, t in enumerate(trechos):
            if _medidas(t) != base:
                v.secoes_trecho.append({"trecho": i, "b": round(t.largura, 3), "h": round(t.altura, 3)})
                dfs = _zero(round(pav.cota - max(t.topo_a, t.topo_b), 3))
                if abs(dfs - v.dfs) > 1e-9:
                    v.secoes_trecho[-1]["dfs"] = dfs
        return v

    def _pontas(self, pav: Pavimento, vigas: list | None = None) -> None:
        """As pontas do eixo vão da face ao centro do pilar ou ao eixo da viga que as recebe; as que dão no mesmo nó ficam no mesmo ponto.
        `vigas`: só estas, as de um nível auxiliar."""
        secoes, vigas = self.secoes_no_nivel(pav), pav.vigas if vigas is None else vigas
        muros = [] if any(v.nivel_auxiliar for v in vigas) else self.linhas_dos_muros(pav, pav.cota)
        eixos = {v.id: [tuple(q) for q in v.pontos] for v in vigas}
        novos: dict[tuple[str, int], tuple[float, float]] = {}
        for v in vigas:
            for i, j in ((0, 1), (-1, -2)):
                p, q = np.array(eixos[v.id][i]), np.array(eixos[v.id][j])
                u = (p - q) / max(np.hypot(*(p - q)), 1e-9)
                novo, longe = _no_pilar(p, u, v.b, secoes, [e for k, e in eixos.items() if k != v.id]), ""
                if novo is None:
                    novo, longe = self._na_viga(v, p, u, vigas, eixos, *_na_altura(v, len(v.pontos) - 2 if i else 0, 1.0 if i else 0.0))
                if novo is None:
                    novo = _no_muro(p, u, muros)
                if novo is not None and (np.array(novo) - q) @ u > PONTA_MINIMA:
                    novos[(v.id, i)] = novo
                if novo is None:
                    self.pontas_livres.append((pav, v, i, p, longe))
        for v in vigas:                                           # o toco entre duas vigas que se encontram no mesmo nó fica como no arquivo
            a, b = (np.array(novos.get((v.id, i), eixos[v.id][i])) for i in (0, -1))
            if len(v.pontos) == 2 and (b - a) @ np.subtract(eixos[v.id][-1], eixos[v.id][0]) <= 0.01 * math.dist(*eixos[v.id]):
                novos = {k: q for k, q in novos.items() if k[0] != v.id}
            if v.dfs_fim is not None and len(v.pontos) == 2:                          # a viga inclinada segue a inclinação até o nó
                a, b = (np.array(q) for q in v.pontos)
                u = (b - a) / math.dist(a, b)
                s = [float((np.array(novos.get((v.id, i), q)) - a) @ u) for i, q in ((0, a), (-1, b))]
                v.dfs, v.dfs_fim = (self.sem_zero(v.dfs + (v.dfs_fim - v.dfs) * x / math.dist(a, b)) for x in s)
            for i in (0, -1):
                if (v.id, i) in novos:
                    v.pontos[i] = (round(float(novos[(v.id, i)][0]), 4), round(float(novos[(v.id, i)][1]), 4))
        nos: list[tuple[float, float]] = []
        for v in vigas:
            for i in (0, -1):
                perto = next((n for n in nos if math.dist(n, v.pontos[i]) < 0.015), None)
                if perto is None:
                    nos.append(v.pontos[i])
                elif math.dist(perto, v.pontos[1 if i == 0 else -2]) > PONTA_MINIMA:
                    v.pontos[i] = perto

    def _encosta_em_outro(self, p, v, i: int, pav: Pavimento) -> str:
        """O nome do pilar, ou da viga de outro pavimento, em que a ponta livre da viga encosta, na altura dela."""
        dfs, h = _na_altura(v, len(v.pontos) - 2 if i else 0, 1.0 if i else 0.0)
        topo = pav.cota - dfs
        for pilar in self.e.pilares:
            for x in self.lances_de.get(pilar.id, ()):
                if x.z0 < topo + 0.05 and x.z1 > topo - h - 0.05 and x.area.distance(Point(p)) < ENCONTRO:
                    return pilar.nome
        for outro in self.e.pavimentos:
            for w in outro.vigas if outro is not pav else ():
                for k, lado in enumerate(itertools.pairwise(w.pontos)):
                    reta = LineString(lado)
                    dela, alta = _na_altura(w, k, reta.project(Point(p)) / max(reta.length, 1e-9))
                    cota = outro.cota - dela
                    if cota - alta - 0.05 < topo + 0.05 and topo - h < cota + 0.05 and reta.distance(Point(p)) < w.b / 2 + ENCONTRO:
                        return f"{outro.nome} {w.nome}"
        return ""

    def _na_viga(self, v, p, u, vigas, eixos, dfs: float, h: float):
        """O encontro com o eixo da viga que recebe a ponta (a mais próxima, no sentido da ponta ou logo atrás dela), e o nome da que passa ali sem
        encontrar a ponta na altura: o pé da rampa fica no pavimento de cima, mas não apoia nas vigas dele."""
        melhor, longe = None, ""
        for w in vigas:
            if w.id == v.id:
                continue
            pts = eixos[w.id]
            for k, (a, b) in enumerate(itertools.pairwise(pts)):
                d = np.subtract(b, a)
                L = float(np.hypot(*d))
                d = d / L
                det = u[0] * d[1] - u[1] * d[0]
                if abs(det) < 0.17:                                  # quase paralelas
                    continue
                r = np.subtract(a, p)
                t = float((r[0] * d[1] - r[1] * d[0]) / det)         # ao longo da ponta
                s = float((r[0] * u[1] - r[1] * u[0]) / det)         # ao longo da outra
                alcance = (w.b / 2 + ENCONTRO) / abs(det)
                # a outra também pode parar na face desta (o canto de duas vigas, sem pilar)
                if abs(t) <= alcance and -(v.b / 2 + ENCONTRO) / abs(det) <= s <= L + (v.b / 2 + ENCONTRO) / abs(det) and (melhor is None or abs(t) < abs(melhor[0])):
                    dela, alta = _na_altura(w, k, s / L)
                    if dfs > dela + alta + FORA_DA_ALTURA or dela > dfs + h + FORA_DA_ALTURA:
                        longe = w.nome
                        continue
                    melhor = t, (p[0] + u[0] * t, p[1] + u[1] * t)
        return (melhor[1], "") if melhor else (None, longe)

    # --- lajes ----------------------------------------------------------------------------------------------------------------
    def lajes(self, areas: dict[str, list] | None = None) -> None:
        """`areas`: {id do pavimento: [(peça que dá os dados, área na planta)]}, as das lajes que já vieram reunidas (pré-moldadas)."""
        por_planta: dict[str, list] = defaultdict(list)
        grupos = defaultdict(list)
        for p in self.do_papel(LAJE):
            if not p.pre:
                grupos[(p.planta, p.nome) if self.lido.do_tqs and p.nome else p.guid].append(p)
        for pecas in grupos.values() if self.lido.do_tqs else _camadas(list(grupos.values())):
            area = gm.limpo(unary_union([gm.projecao(p.vertices, p.triangulos) for p in pecas]), 0.002)
            topo = max(p.z[1] for p in pecas)
            if area.is_empty or area.area < 0.05:
                for p in pecas:
                    self.relatorio.deixar(p, "laje sem área na planta")
                continue
            por_planta[self.nivel_de(pecas[0], topo).id].append((pecas, area))
        for chave, lista in (areas or {}).items():
            por_planta[chave] += lista
        for pav in self.e.pavimentos:
            if por_planta.get(pav.id):
                self._lajes_da_planta(pav, por_planta[pav.id])

    def _lajes_da_planta(self, pav: Pavimento, lajes: list) -> None:
        from estructo.geometria.solidos import faixa_viga
        from estructo.modelo.contorno_lajes import eixos_dos_paineis
        secoes = self.secoes_no_nivel(pav)
        eixos = [LineString(x) for x in eixos_dos_paineis(pav.vigas, [], [tuple(s.exterior.coords[:-1]) for s in secoes])]
        faixas = []
        for v in pav.vigas:
            secao = {t["trecho"]: t["b"] for t in v.secoes_trecho}
            for i, (a, b) in enumerate(zip(v.pontos, v.pontos[1:])):
                if math.dist(a, b) > 1e-6:
                    faixas.append(Polygon(faixa_viga(a, b, secao.get(i, v.b), v.alinhamento, v.excentricidade)))
        for v in pav.vigas:                                # o canto de duas vigas sem pilar: o quadrado que falta entre as faixas
            for p, q in ((v.pontos[0], v.pontos[1]), (v.pontos[-1], v.pontos[-2])):
                if any(w.id != v.id and LineString(w.pontos).distance(Point(p)) < 2e-3 for w in pav.vigas):
                    u = np.subtract(p, q) / math.dist(p, q)
                    faixas.append(LineString([p, tuple(np.array(p) + u * v.b / 2)]).buffer(v.b / 2, cap_style="flat"))
        for linha, t in self.linhas_dos_muros(pav, pav.cota):              # a laje apoia no meio do topo do muro
            eixos.append(linha)
            faixas.append(linha.buffer(t / 2, cap_style="flat", join_style="mitre"))
        cheio = unary_union([*faixas, *secoes]) if faixas or secoes else Polygon()
        rede = _arranjo(eixos)
        prontas = []
        for pecas, area in lajes:
            faces = self._faces(area, rede, cheio, secoes)
            if not faces:
                if area.difference(cheio.buffer(0.02)).area > 0.10:
                    for p in pecas:
                        self.relatorio.deixar(p, "o contorno da laje não fecha com as vigas")
                continue                                  # a faixa que fica toda em cima das vigas não é laje
            fora = area.difference(unary_union([cheio, *faces]).buffer(0.03, join_style="mitre")).area
            if fora > 0.10:
                self.relatorio.diferentes["lajes com uma parte que não fecha com as vigas e ficou de fora"].append(f"{pav.nome} {pecas[0].nome or 'laje'} ({fora:.2f} m²)".replace(".", ","))
            for face in faces:
                prontas.append((pecas, area, face))
        prontas = _sem_sobreposicao(prontas, self.relatorio)
        prontas.sort(key=lambda x: (_natural(x[0][0].nome), x[0][0].numero))
        for (pecas, area, face), (nome, _t) in zip(prontas, _nomes([(x[0][0].nome, 0) for x in prontas], "L", repete=True)):
            laje = self._laje(pav, pecas, area, face, nome, cheio)
            pav.lajes.append(laje)
            self.relatorio.usar(*pecas)
            self.pecas_da_laje[pav.id].append((laje, pecas))
            self.relatorio.criados[("Laje", CONCRETO)] += 1
        self._bordos(pav, eixos)

    def _faces(self, area, rede, cheio, secoes) -> list[Polygon]:
        """Os painéis que a laje cobre, limitados pelos eixos das vigas e, onde não há viga, pela borda da própria laje."""
        perto = area.buffer(1.0)
        linhas = [rede.intersection(perto)] if not rede.is_empty else []
        folgado = cheio.buffer(0.03)
        for parte in gm._poligonos(area):
            solta = LineString(parte.exterior.coords).difference(folgado)
            for s in _linhas(linemerge(solta) if solta.geom_type == "MultiLineString" else solta):
                if s.length > 0.05:
                    linhas.append(_ate_os_eixos(s, rede, secoes))
        if not linhas:
            return []
        rede_local = _arranjo(linhas)
        saida = []
        for f in polygonize(rede_local):
            livre = f.difference(cheio)
            if livre.area < 0.02:
                continue
            coberta = livre.intersection(area.buffer(0.03)).area
            if coberta > 0.6 * livre.area:
                saida += _sem_miolo(f)
        return saida

    def _laje(self, pav: Pavimento, pecas: list[Peca], area, face: Polygon, nome: str, cheio):
        contorno = [(round(x, 4), round(y, 4)) for x, y in _sem_alinhados(face)]
        laje = el.Laje(nome=nome, contorno=contorno)
        z1, z0 = max(p.z[1] for p in pecas), min(p.z[0] for p in pecas)
        plano = gm.plano_de_cima(pecas[0].vertices, pecas[0].triangulos) if len(pecas) == 1 else None
        if plano is not None and math.hypot(*plano[:2]) > 0.02:
            espessura = _espessura_vertical(pecas[0], area)
            laje.espessura = round(espessura * math.cos(math.atan(math.hypot(*plano[:2]))), 3)
            laje.rampa = [_zero(round(pav.cota - (plano[0] * x + plano[1] * y + plano[2]), 4)) for x, y in contorno]
            self.relatorio.avisos.append(f"{pav.nome} {nome}: laje inclinada, com o desnível de cada vértice do contorno")
        else:
            laje.espessura, laje.rebaixo = round(z1 - z0, 3), _zero(round(pav.cota - z1, 3))
        for furo in gm._poligonos(face.difference(cheio).difference(area).buffer(-0.03).buffer(0.03, join_style="mitre")):
            if furo.area > FURO_MINIMO:
                furo = furo.intersection(face).simplify(0.002)
                for q in gm._poligonos(furo):
                    laje.furos.append([(round(x, 4), round(y, 4)) for x, y in _sem_alinhados(q)])
        if laje.furos:
            centro, livre = posicao_do_titulo(laje), Polygon(contorno).difference(unary_union([Polygon(f).buffer(0.20) for f in laje.furos]))
            if not livre.is_empty and not livre.contains(Point(centro)):
                q = max(gm._poligonos(livre), key=lambda g: g.area).representative_point()
                laje.deslocamento_titulo = (round(q.x - centro[0], 3), round(q.y - centro[1], 3))
        from estructo.bim.edificio_ifc_lajes import completar
        completar(self, pav, laje, pecas)
        return laje

    def _bordos(self, pav: Pavimento, eixos) -> None:
        """Os lados das lajes sem viga embaixo: fechamento de bordo."""
        com_viga = unary_union([x.buffer(2e-3) for x in eixos]) if eixos else Polygon()
        lados = []
        for lj in pav.lajes:
            for a, b in zip(lj.contorno, lj.contorno[1:] + lj.contorno[:1]):
                s = LineString([a, b])
                if s.length > 0.02 and s.difference(com_viga).length > 0.02:
                    lados.append(s if s.intersection(com_viga).length < 0.02 else s.difference(com_viga))
        if not lados:
            return
        juntos = unary_union(lados)
        for k, s in enumerate(_linhas(linemerge(juntos) if juntos.geom_type == "MultiLineString" else juntos), 1):
            pontos = [(round(x, 4), round(y, 4)) for x, y in s.coords]
            pav.bordos.append(el.FechamentoBordo(nome=f"B{k}", pontos=pontos))

    # --- fundações ------------------------------------------------------------------------------------------------------------
    def fundacoes(self) -> None:
        from estructo.fundacoes.blocos.contrato import Estaca
        estacas = []
        for p in self.do_papel(ESTACA):
            z0, z1 = p.z
            s = gm.secao_do_pilar(gm.corte(p.vertices, p.triangulos, 2, (z0 + z1) / 2))
            if s is None:
                self.relatorio.deixar(p, "estaca sem seção")
                continue
            diametro = s.b if s.forma == "Circular" else math.sqrt(4 * (s.b * s.h) / math.pi)
            estacas.append((p, s.centro, round(diametro, 3), round(z1 - z0, 2), z1))
        pes = [(p, Point(p.x, p.y) if p.insercao == "Centro" or p.id not in self.lances_de else gm.multi(self.lances_de[p.id][0].area).centroid) for p in self.e.pilares]
        presas = set()
        blocos, sapatas = [], []
        for p in self.do_papel(FUNDACAO):
            area = gm.limpo(unary_union([gm.projecao(p.vertices, p.triangulos)]))
            if area.is_empty:
                self.relatorio.deixar(p, "fundação sem área na planta")
                continue
            area = Polygon(max(gm._poligonos(area), key=lambda q: q.area).exterior)
            debaixo = [k for k, x in enumerate(estacas) if k not in presas and area.buffer(0.02).contains(Point(x[1])) and x[4] > p.z[0] - 0.30]
            presas.update(debaixo)
            (blocos if debaixo or p.medidas.get("Tipo") == "Bloco" else sapatas).append((p, area, [estacas[k] for k in debaixo]))
        for lista, prefixo in ((blocos, "B"), (sapatas, "S")):
            lista.sort(key=lambda x: (_natural(x[0].nome), x[0].numero))
            for (p, area, cabecas), (nome, _t) in zip(lista, _nomes([(x[0].nome, x[0].numero) for x in lista], prefixo)):
                pav = self.nivel_de_fundacao(p)
                centro, angulo, _b, _h = gm._retangulo_minimo(area)
                local = _nos_eixos_de(centro, angulo)
                em_cima = [q for q, pe in pes if area.buffer(0.02).contains(pe) and q.nasce_pavimento_id == pav.id]
                z0, z1 = p.z
                self.relatorio.usar(p, *(x[0] for x in cabecas))
                if prefixo == "S" and len(em_cima) > 3:
                    self.relatorio.diferentes["fundações com mais de três pilares, lançadas como sapata; se for radier, troque o elemento"].append(nome)
                comum = {"nome": nome, "origem": (round(centro[0], 4), round(centro[1], 4)), "angulo": round(angulo, 6),
                             "contorno": [local(q) for q in _sem_alinhados(area)], "altura": round(z1 - z0, 3),
                             "desnivel_topo": _zero(round(pav.cota - z1, 3)), "pilares": [q.id for q in em_cima]}
                if prefixo == "B":
                    f = el.BlocoEstacas(**comum, embutimento=round(max(0.0, max((x[4] for x in cabecas), default=z0) - z0), 3),
                                        estacas=[Estaca(f"E{i}", *local(x[1]), x[2], comprimento=x[3]) for i, x in enumerate(cabecas, 1)])
                    pav.blocos.append(f)
                    self.relatorio.criados[("Bloco sobre estacas", CONCRETO)] += 1
                    self.relatorio.criados[("Estaca", CONCRETO)] += len(cabecas)
                    if not cabecas:
                        self.relatorio.avisos.append(f"{nome}: bloco sem estaca no arquivo; lance as estacas")
                else:
                    f = el.Sapata(tipo=el.TIPOS_SAPATA[0] if len(em_cima) <= 1 else el.TIPOS_SAPATA[1], altura_borda=round(_altura_da_borda(p), 3), **comum)
                    pav.sapatas.append(f)
                    self.relatorio.criados[("Sapata", CONCRETO)] += 1
                for q in em_cima:
                    q.nasce_em = el.APOIOS_PILAR[3]
                    if not q.altura_fundacao:
                        q.rebaixo_base = max(0.0, comum["desnivel_topo"])
        for k, x in enumerate(estacas):
            if k not in presas:
                self.relatorio.deixar(x[0], "estaca sem bloco em cima")
        if blocos or sapatas:
            self.e.fundacao = "Blocos sobre estacas" if len(blocos) >= len(sapatas) else "Sapatas"

    def nivel_de_fundacao(self, p: Peca) -> Pavimento:
        pav = self.planta_do_arquivo.get(p.planta)
        if pav is not None and abs(pav.cota - p.z[1]) < 2.0:
            return pav
        return min(self.e.pavimentos, key=lambda q: abs(q.cota - p.z[1]))

    def apoio_dos_pilares(self) -> None:
        """O pilar que nasce acima da fundação nasce na viga ou na laje que passa embaixo dele."""
        from estructo.geometria.solidos import faixa_viga
        por_id = {p.id: p for p in self.e.pavimentos}
        for p in self.e.pilares:
            if p.nasce_em != el.APOIOS_PILAR[0] or p.id not in self.lances_de:
                continue
            pav, area = por_id[p.nasce_pavimento_id], self.lances_de[p.id][0].area
            if pav is self.e.pavimentos[0] and not pav.vigas:
                continue
            vigas = [Polygon(faixa_viga(a, b, v.b, v.alinhamento, v.excentricidade)) for v in pav.vigas for a, b in zip(v.pontos, v.pontos[1:]) if math.dist(a, b) > 1e-6]
            if any(f.intersection(area).area > 0.3 * area.area for f in vigas):
                p.nasce_em = el.APOIOS_PILAR[1]
            elif any(Polygon(lj.contorno).intersection(area).area > 0.5 * area.area for lj in pav.lajes):
                p.nasce_em = el.APOIOS_PILAR[2]
            if p.nasce_em != el.APOIOS_PILAR[0]:
                p.rebaixo_base = 0.0
        for p in self.e.pilares:                                                # o pé lançado contra o do arquivo
            if p.id in self.lances_de:
                pav, z0 = por_id[p.nasce_pavimento_id], self.lances_de[p.id][0].z0
                pe = pav.cota - (p.rebaixo_base or 0.0) - (p.altura_fundacao or 0.0)
                viga = max((v.h + (v.dfs or 0.0) for v in pav.vigas), default=0.0) if p.nasce_em == el.APOIOS_PILAR[1] else 0.0       # começa no fundo dela
                if not pe - max(viga + 0.05, EMENDA) <= z0 <= pe + 0.30:
                    self.relatorio.diferentes["pilares que começam em outra altura no arquivo; confira onde nascem"].append(p.nome)


# --- ajudas -----------------------------------------------------------------------------------------------------------------------
def _camadas(grupos: list[list[Peca]]) -> list[list[Peca]]:
    """A capa e as nervuras da mesma laje em corpos separados, um em cima do outro, com o mesmo nome e a mesma planta."""
    saida: list[list[Peca]] = []
    for pecas in sorted(grupos, key=lambda g: -g[0].z[1]):
        p = pecas[0]
        sombra = gm.projecao(p.vertices, p.triangulos)
        dona = next((g for g in saida if p.nome and g[0].nome == p.nome and g[0].planta == p.planta and abs(min(q.z[0] for q in g) - p.z[1]) < 0.005
                     and gm.projecao(g[0].vertices, g[0].triangulos).intersection(sombra).area > 0.5 * sombra.area), None)
        if dona is None:
            saida.append(list(pecas))
        else:
            dona += pecas
    return saida


def _sombra(p: Peca, perto: Polygon | None):
    """A projeção da peça na planta; vazia quando ela fica longe de `perto`."""
    if perto is None:
        return gm.projecao(p.vertices, p.triangulos)
    (x0, y0), (x1, y1) = p.vertices[:, :2].min(0), p.vertices[:, :2].max(0)
    a, b, c, d = perto.bounds
    return Polygon() if x1 < a or c < x0 or y1 < b or d < y0 else gm.projecao(p.vertices, p.triangulos)


def _nos_eixos_de(centro, angulo: float):
    """A função que leva um ponto da planta para os eixos do bloco ou da sapata."""
    c, s = math.cos(angulo), math.sin(angulo)
    return lambda q: (round((q[0] - centro[0]) * c + (q[1] - centro[1]) * s, 4) + 0.0, round(-(q[0] - centro[0]) * s + (q[1] - centro[1]) * c, 4) + 0.0)


def _zero(x: float) -> float:
    return 0.0 if abs(x) < 0.0015 else x + 0.0


def _mais_comum(valores, padrao, menor: bool = False):
    """O valor mais repetido; no empate, o maior, ou o `menor`."""
    if not valores:
        return padrao
    conta = Counter(round(v, 2) for v in valores)
    escolhido = max(conta, key=lambda v: (conta[v], -v if menor else v))
    return float(np.median([v for v in valores if abs(v - escolhido) <= 0.006]))


def _na_altura(v, trecho: int, onde: float) -> tuple[float, float]:
    """(quanto o topo desce do pavimento, altura) da viga num ponto do trecho; `onde` vai de 0 a 1."""
    s = next((t for t in v.secoes_trecho if t["trecho"] == trecho), {})
    dfs = s.get("dfs", v.dfs)
    return (dfs if v.dfs_fim is None else dfs + (v.dfs_fim - dfs) * min(max(onde, 0.0), 1.0)), s.get("h", v.h)


def _em_cima_do_telhado(p: Peca, topo: float, inclinadas) -> bool:
    """A viga plana da cumeeira, no alto das inclinadas: é do pavimento do beiral, e não de um pavimento novo."""
    return any(z0 + 0.05 < topo < z1 + 0.15 and _sombra(p, None).distance(s) < 0.40 for s, z0, z1 in inclinadas)


def _topo_plano(p: Peca) -> bool:
    plano = gm.plano_de_cima(p.vertices, p.triangulos)
    return plano is not None and math.hypot(*plano[:2]) < 0.005


def _pes_das_pilhas(pecas) -> list[float]:
    """O pé do lance mais baixo de cada pilar: os lances de cima não dizem onde fica a fundação."""
    pilhas: list[list] = []
    for p in sorted(pecas, key=lambda p: p.z[0]):
        c = (p.vertices[:, :2].min(0) + p.vertices[:, :2].max(0)) / 2
        if not any(math.dist(c, q[0]) < 0.50 for q in pilhas):
            pilhas.append([c, p.z[0]])
    return [z for _c, z in pilhas]


def _diferenca_do_pilar(x: _Lance) -> str:
    """O que o lance do arquivo tem e o pilar lançado não mostra: o vazio, a abertura da parede ou a seção que muda."""
    cortes = [gm.corte(x.peca.vertices, x.peca.triangulos, 2, x.z0 + f * (x.z1 - x.z0)) for f in (0.10, 0.50, 0.90)]
    if len([q for q in gm._poligonos(gm.limpo(cortes[1])) if q.area > 0.005]) > 1:
        return COM_ABERTURA
    cheia = Polygon(max(gm._poligonos(x.area), key=lambda q: q.area).exterior).area
    if cortes[1].area < CHEIA * cheia:
        return PILAR_VAZADO
    lancado = cheia * (x.z1 - x.z0)
    if abs(gm.volume(x.peca.vertices, x.peca.triangulos) - lancado) > VOLUME * lancado and x.peca.papel == PAREDE:
        return JANELA
    if abs(gm.volume(x.peca.vertices, x.peca.triangulos) - lancado) > VOLUME * lancado:
        return PILAR_VARIAVEL
    return PILAR_VARIAVEL if any(not c.is_empty and abs(c.area - cheia) > (1 - CHEIA) * cheia for c in cortes) else ""


def _em_degraus(t: gm.Trecho) -> list[gm.Trecho]:
    """A mísula em trechos de altura e largura constantes, cada um com as do meio dele."""
    hb, bb = (t.altura if t.altura_b is None else t.altura_b), (t.largura if t.largura_b is None else t.largura_b)
    if abs(hb - t.altura) <= 0.02 and abs(bb - t.largura) <= 0.02:
        t.altura_b = t.largura_b = None
        return [t]
    a, b = np.array(t.a), np.array(t.b)
    entre = lambda x, y, k: x + (y - x) * k
    return [gm.Trecho(tuple(entre(a, b, i / DEGRAUS)), tuple(entre(a, b, (i + 1) / DEGRAUS)), entre(t.largura, bb, (i + 0.5) / DEGRAUS), entre(t.topo_a, t.topo_b, i / DEGRAUS),
                      entre(t.topo_a, t.topo_b, (i + 1) / DEGRAUS), entre(t.altura, hb, (i + 0.5) / DEGRAUS), t.secao,
                      entre(t.altura, hb, (i + 0.5) / DEGRAUS)) for i in range(DEGRAUS)]


def _grupos(valores, folga: float) -> list[float]:
    saida: list[list[float]] = []
    for v in sorted(valores):
        if saida and v - saida[-1][-1] <= folga:
            saida[-1].append(v)
        else:
            saida.append([v])
    return [_mais_comum(g, g[0]) for g in saida]


def _natural(texto: str) -> list:
    return [(0, int(p), "") if p.isdigit() else (1, 0, p.lower()) for p in re.split(r"(\d+)", texto or "￿") if p]


def _nomes(pedidos: list[tuple[str, int]], prefixo: str, repete: bool = False) -> list[tuple[str, str]]:
    """(nome, título) de cada elemento. O nome do arquivo vale se é curto e não se repete. O que se repete (a marca de peças iguais) vira o
    título, e o nome sai do número do TQS. `repete`: a laje que as vigas dividem fica com o nome e uma letra."""
    curtos = [t.split("/")[0].strip() if t.count("/") == 1 else t.strip() for t, _n in pedidos]
    vale = [bool(t) and (bool(_NOME_CURTO.match(t)) or n > 0 and len(t) <= 24) for t, (_x, n) in zip(curtos, pedidos)]
    conta = Counter(t for t, v in zip(curtos, vale) if v)
    usados: set[str] = {t for t, v in zip(curtos, vale) if v and conta[t] == 1}
    saida: list[tuple[str, str]] = []
    seguinte = 1
    repetidos: Counter = Counter()
    for t, v, (_x, n) in zip(curtos, vale, pedidos):
        if v and conta[t] == 1:
            saida.append((t, ""))
            continue
        if v and repete:
            repetidos[t] += 1
            k = repetidos[t]
            nome = t if k == 1 else f"{t}{chr(96 + k)}" if k <= 26 else f"{t}-{k}"
        else:
            nome = f"{prefixo}{n}" if n > 0 else ""
            k = 1
            while nome and nome in usados:
                k += 1
                nome = f"{prefixo}{n}-{k}"
        while not nome or nome in usados:
            nome, seguinte = f"{prefixo}{seguinte}", seguinte + 1
        usados.add(nome)
        saida.append((nome, t if v and not repete else ""))
    return saida


def _medidas(t: gm.Trecho) -> tuple:
    return round(t.largura, 2), round(t.altura, 2), round(max(t.topo_a, t.topo_b), 2)


def _iguais(trechos: list[gm.Trecho]) -> list[gm.Trecho]:
    # a sobra do cruzamento com outra viga, entre dois trechos iguais, é a mesma viga
    trechos = [t for k, t in enumerate(trechos) if not (0 < k < len(trechos) - 1 and t.comprimento < PEDACO and _medidas(trechos[k - 1]) == _medidas(trechos[k + 1]))]
    saida = [trechos[0]]
    for t in trechos[1:]:
        u = saida[-1]
        if _medidas(u)[:2] == _medidas(t)[:2] and abs(u.topo_b - t.topo_a) < 0.006:
            saida[-1] = gm.Trecho(u.a, t.b, u.largura, u.topo_a, t.topo_b, u.altura, u.secao)
        else:
            saida.append(t)
    return saida


def _meio(a: gm.Trecho, b: gm.Trecho):
    return ((a.b[0] + b.a[0]) / 2, (a.b[1] + b.a[1]) / 2)


def _no_eixo(pontos, corpo: gm.Trecho):
    """Todos os pontos na reta do trecho principal: o recorte da ponta e os milímetros entre os pedaços não quebram o eixo."""
    a, u = np.array(corpo.a), np.array(corpo.direcao)
    return [tuple(a + u * ((np.array(p) - a) @ u)) for p in pontos]


def _sem_medidas(p: Peca, do_tqs: bool) -> bool:
    """O nó da viga no TQS: o pedaço dentro do pilar ou do cruzamento, que vem sem as medidas."""
    return do_tqs and not p.pre and not any(k in p.medidas for k in ("Altura", "Secao"))


def _curto(trechos, largura: float) -> bool:
    return sum(t.comprimento for t in trechos) < 1.5 * max(largura, *(t.largura for t in trechos))


def _alcance(p: Peca, do_tqs: bool) -> float:
    """O vão entre pedaços da mesma viga: a pré-moldada é uma peça só, com os dentes encostados no corpo; no TQS o título já diz que é a mesma."""
    return 0.03 if p.pre else 8.0 if do_tqs else 0.05


def _alinhada(r: _Reta, x: _Reta, vao: float) -> bool:
    """`x` continua `r`: na mesma reta, no mesmo nível, e a no máximo `vao` dela."""
    u = np.subtract(r.b, r.a)
    L = float(np.hypot(*u))
    u = u / L
    n = np.array([-u[1], u[0]])
    if any(abs(np.subtract(q, r.a) @ n) > 0.03 for q in (x.a, x.b)):
        return False
    s = sorted(float(np.subtract(q, r.a) @ u) for q in (x.a, x.b))
    if s[0] > L + vao or s[1] < -vao:
        return False
    for t in r.trechos:                                      # a outra camada, por cima da mesma reta, não é continuação
        q = sorted(float(np.subtract(w, r.a) @ u) for w in (t.a, t.b))
        if min(s[1], q[1]) - max(s[0], q[0]) > 0.25 * min(q[1] - q[0], s[1] - s[0]):
            return False
    return abs(max(r.trechos[-1].topo_b, r.trechos[0].topo_a) - max(x.trechos[0].topo_a, x.trechos[-1].topo_b)) < 1.0


def _com_dente(trechos) -> bool:
    """Se uma das pontas é bem mais baixa que o corpo, com o mesmo topo."""
    if len(trechos) < 2:
        return False
    corpo = max(trechos, key=lambda t: t.comprimento)
    return any(t is not corpo and 0.10 < t.comprimento < 0.60 and t.altura < 0.75 * corpo.altura and abs(t.topo_a - corpo.topo_a) < 0.02 for t in (trechos[0], trechos[-1]))


def _inclinacao(t: gm.Trecho) -> float:
    return (t.topo_b - t.topo_a) / max(t.comprimento, 1e-9) if t.comprimento > 0.05 else 0.0


def _mesma_inclinacao(r: _Reta, x: _Reta) -> bool:
    """Duas retas só são a mesma viga se as duas são horizontais ou se uma segue a inclinação da outra, no mesmo topo."""
    sentido = 1.0 if np.subtract(r.b, r.a) @ np.subtract(x.b, x.a) > 0 else -1.0
    a, b = (max(q.trechos, key=lambda t: t.comprimento) for q in (r, x))
    i, j = _inclinacao(a), sentido * _inclinacao(b)
    if max(abs(i), abs(j)) < 0.005:
        return True
    no_eixo = a.topo_a + i * float(np.subtract(b.a, a.a) @ np.array(a.direcao))
    return abs(i - j) < 0.005 and abs(no_eixo - b.topo_a) < 0.02


def _por_inclinacao(r: _Reta) -> list[_Reta]:
    """A viga quebrada em altura (duas águas, rampa e patamar) num corpo só: uma viga por inclinação. A pré-moldada é uma peça só, e não se divide."""
    if r.curva or r.pecas[0].pre or max(abs(_inclinacao(t)) for t in r.trechos) < 0.005:
        return [r]
    grupos = [[r.trechos[0]]]
    for t in r.trechos[1:]:
        if t.comprimento > 0.05 and abs(_inclinacao(t) - _inclinacao(grupos[-1][-1])) > 0.01:
            grupos.append([t])
        else:
            grupos[-1].append(t)
    return [_Reta(g, list(r.pecas), dividida=len(grupos) > 1) for g in grupos]


def _topo_confere(pav: Pavimento, v, reta: _Reta) -> bool:
    """O topo lançado contra o do arquivo, no meio e nas pontas de cada trecho."""
    a, L = np.array(v.pontos[0]), math.dist(v.pontos[0], v.pontos[-1])
    u = np.subtract(v.pontos[-1], v.pontos[0]) / max(L, 1e-9)
    nos = [float(np.subtract(q, a) @ u) for q in v.pontos]
    dfs = {t["trecho"]: t.get("dfs", v.dfs) for t in v.secoes_trecho}
    for t in reta.trechos:
        if t.comprimento < PEDACO or reta.curva:
            continue
        for f in (0.02, 0.5, 0.98):
            s = float((np.array(t.a) + f * np.subtract(t.b, t.a) - a) @ u)
            k = next((i for i in range(len(nos) - 1) if s <= nos[i + 1] + 1e-6), len(nos) - 2)
            desce = v.dfs + (v.dfs_fim - v.dfs) * s / L if v.dfs_fim is not None else dfs.get(k, v.dfs)
            if abs(pav.cota - desce - (t.topo_a + f * (t.topo_b - t.topo_a))) > 0.03:
                return False
    return True


def _vao(r: _Reta, x: _Reta):
    """O eixo escondido entre as duas; None quando se encostam."""
    a, b = min(((p, q) for p in (r.a, r.b) for q in (x.a, x.b)), key=lambda s: math.dist(*s))
    return LineString([a, b]) if math.dist(a, b) > 1e-6 else None


def _juntar(r: _Reta, x: _Reta) -> None:
    u = np.subtract(r.b, r.a)
    trechos = [*r.trechos, *[t if np.subtract(t.b, t.a) @ u > 0 else gm.Trecho(t.b, t.a, t.largura, t.topo_b, t.topo_a, t.altura, gm.espelhada(t.secao), t.altura_b, t.largura_b) for t in x.trechos]]
    r.trechos = sorted(trechos, key=lambda t: float(np.array(t.a) @ u))
    r.pecas += x.pecas


def _esticar(r: _Reta, vertices, vao: float = 0.05) -> bool:
    """A peça curta encostada numa ponta da reta leva a ponta até o fim dela."""
    u = np.subtract(r.b, r.a)
    L = float(np.hypot(*u))
    u = u / L
    n = np.array([-u[1], u[0]])
    q = np.asarray(vertices)[:, :2] - np.array(r.a)
    s, t = q @ u, q @ n
    if abs(t.mean()) > 0.5 or s.min() > L + vao or s.max() < -vao:
        return False
    if s.max() > L + 1e-3:
        r.trechos[-1].b = tuple(np.array(r.a) + u * s.max())
    if s.min() < -1e-3:
        r.trechos[0].a = tuple(np.array(r.a) + u * s.min())
    return True


def _no_pilar(p, u, largura, secoes, outros=()):
    """O nó da viga no pilar: o encontro com o eixo de outra viga que passa por ele ou chega nele; sozinha, o centro do pilar projetado no eixo
    dela; fora da seção, o meio do trecho do eixo dentro dela."""
    adiante = LineString([p - u * 0.01, p + u * ENCONTRO]).buffer(0.45 * largura, cap_style="flat")          # a ponta que já passou do pilar não volta
    for s in secoes:
        if not s.intersects(adiante):
            continue
        c = np.array([s.centroid.x, s.centroid.y])
        q = p + u * ((c - p) @ u)
        nos = []
        for eixo in outros:
            for a, b in itertools.pairwise(eixo):
                if LineString([a, b]).distance(s) > ENCONTRO or (x := _cruzamento(p, u, a, b)) is None:
                    continue
                if s.buffer(0.01).contains(Point(x)):
                    nos.append(x)
        if nos:
            no = min(nos, key=lambda x: math.dist(x, q))
            return float(no[0]), float(no[1])
        if s.buffer(0.01).contains(Point(q)):
            return float(q[0]), float(q[1])
        corda = s.intersection(LineString([p - u * VAO_NO_PILAR, p + u * VAO_NO_PILAR]))
        if not corda.is_empty and corda.length > 0.02:
            m = corda.interpolate(0.5, normalized=True) if corda.geom_type == "LineString" else corda.centroid
            return float(m.x), float(m.y)
    return None


def _no_muro(p, u, muros):
    """O encontro com a linha do meio do fuste do muro em que a viga chega de frente."""
    for linha, t in muros:
        if linha.distance(Point(p)) > t / 2 + ENCONTRO:
            continue
        for a, b in itertools.pairwise(linha.coords):
            x = _cruzamento(p, u, a, b)
            if x is not None and math.dist(x, p) <= t + ENCONTRO and LineString([a, b]).distance(Point(x)) < t:
                return float(x[0]), float(x[1])
    return None


def _cruzamento(p, u, a, b):
    """O encontro da reta por p na direção u com a reta a-b; None se quase paralelas."""
    d = np.subtract(b, a)
    d = d / max(np.hypot(*d), 1e-9)
    det = u[0] * d[1] - u[1] * d[0]
    if abs(det) < 0.17:
        return None
    r = np.subtract(a, p)
    t = (r[0] * d[1] - r[1] * d[0]) / det
    return p[0] + u[0] * t, p[1] + u[1] * t


def _linhas(g) -> list[LineString]:
    if g.is_empty:
        return []
    return [g] if g.geom_type in ("LineString", "LinearRing") else [x for q in getattr(g, "geoms", ()) for x in _linhas(q)]


def _ate_os_eixos(s: LineString, rede, secoes):
    """A borda livre, esticada nas duas pontas até o eixo da viga em que ela termina; no pilar sem viga, até o centro dele."""
    if s.is_ring:
        return s
    pontos = [np.array(q) for q in s.coords]
    for i, j in ((0, 1), (-1, -2)):
        p = pontos[i]
        u = (p - pontos[j]) / max(np.hypot(*(p - pontos[j])), 1e-9)
        raio = LineString([p, p + u * 1.2])
        achado = rede.intersection(raio) if not rede.is_empty else LineString()
        if not achado.is_empty:
            perto = min((np.array(q.coords[0]) for q in _pontos(achado)), key=lambda q: np.hypot(*(q - p)))
            pontos[i] = perto + u * 1e-4                        # passa um fio do eixo, para o arranjo fechar
            continue
        pilar = next((q for q in secoes if q.distance(Point(p)) < 0.05), None)
        novo = np.array([pilar.centroid.x, pilar.centroid.y]) if pilar is not None else None
        if novo is None and not rede.is_empty and rede.distance(Point(p)) < 0.60:      # sai de lado: o pé da perpendicular ao eixo
            q = rede.interpolate(rede.project(Point(p))) if rede.geom_type == "LineString" else _mais_perto(rede, p)
            novo = np.array([q.x, q.y])
            novo = novo + (novo - p) / max(np.hypot(*(novo - p)), 1e-9) * 1e-4
        if novo is not None:
            pontos.insert(0, novo) if i == 0 else pontos.append(novo)
    return LineString(pontos)


def _arranjo(linhas):
    """As linhas partidas nos encontros, numa malha de décimos de milímetro: a ponta que para no eixo de outra conta como nó."""
    import shapely
    return shapely.unary_union(linhas, grid_size=GRADE) if linhas else LineString()


def _mais_perto(g, p):
    from shapely.ops import nearest_points
    return nearest_points(g, Point(p))[0]


def _pontos(g) -> list:
    if g.geom_type == "Point":
        return [g]
    if g.geom_type == "LineString":
        return [Point(g.coords[0]), Point(g.coords[-1])]
    return [x for q in getattr(g, "geoms", ()) for x in _pontos(q)]


def _sem_alinhados(p: Polygon, tol: float = 5e-4) -> list[tuple[float, float]]:
    pts = [tuple(map(float, q)) for q in p.exterior.coords][:-1]
    mudou = True
    while mudou and len(pts) > 3:
        mudou = False
        for i in range(len(pts)):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
            if math.dist(a, b) < tol or LineString([a, c]).distance(Point(b)) < tol and math.dist(a, c) > tol:
                del pts[i]
                mudou = True
                break
    return pts


def _sem_miolo(face: Polygon) -> list[Polygon]:
    """A laje em volta de um miolo (a marquise em volta do edifício) não cabe num contorno só: é cortada no prolongamento do lado mais comprido
    do miolo, que é o eixo de uma viga. O furo pequeno, sem viga em volta, continua furo."""
    dentro = [Polygon(r) for r in face.interiors]
    dentro = [q for q in dentro if q.area > 0.05]
    if not dentro:
        return [Polygon(face.exterior)]
    lados = [(a, b) for q in dentro for a, b in zip(q.exterior.coords, q.exterior.coords[1:])]
    a, b = (np.array(q) for q in max(lados, key=lambda s: math.dist(*s)))
    u = (b - a) / np.hypot(*(b - a))
    alcance = 2.0 * math.hypot(face.bounds[2] - face.bounds[0], face.bounds[3] - face.bounds[1])
    from shapely.ops import split
    partes = [q for q in gm._poligonos(split(face, LineString([a - u * alcance, a + u * alcance]))) if q.area > 0.02]
    return [r for q in partes for r in _sem_miolo(q)] if len(partes) > 1 else [Polygon(face.exterior)]


def _sem_sobreposicao(prontas: list, relatorio: Relatorio) -> list:
    """Duas peças na mesma área (o arquivo com a laje e o piso por cima dela): fica a de cima mais grossa, com aviso."""
    saida: list = []
    for x in sorted(prontas, key=lambda x: -(max(p.z[1] for p in x[0]) - min(p.z[0] for p in x[0]))):
        outra = next((y for y in saida if y[2].intersection(x[2]).area > 0.5 * min(y[2].area, x[2].area)), None)
        if outra is None:
            saida.append(x)
        elif outra[0] is not x[0]:
            relatorio.avisos.append(f"{x[0][0].nome or 'laje'}: na mesma área de {outra[0][0].nome or 'outra laje'}; ficou a mais espessa")
    return saida


def _espessura_vertical(p: Peca, area) -> float:
    """Volume ÷ área em planta."""
    return gm.volume(p.vertices, p.triangulos) / max(area.area, 1e-9)


def _altura_da_borda(p: Peca) -> float:
    """A altura da face vertical de fora: a da sapata reta é a altura toda."""
    z0, z1 = p.z
    fora = [q[2] for q in p.vertices if z0 + 1e-3 < q[2] < z1 - 1e-3]
    if not fora:
        return z1 - z0
    for z in sorted(set(np.round(fora, 3))):
        if gm.corte(p.vertices, p.triangulos, 2, min(z + 0.01, z1 - 1e-4)).area < 0.98 * gm.corte(p.vertices, p.triangulos, 2, z0 + 0.005).area:
            return float(z) - z0
    return z1 - z0

