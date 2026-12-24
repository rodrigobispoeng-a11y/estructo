"""MF.1: modelo da calculadora de elementos finitos (Ferramentas › Calculadora › Elementos finitos). Sem Qt.

Um modelo é geometria (pontos, barras e áreas) mais propriedades, vínculos, casos de carga e combinações; a malha sai dele
(`malha.gerar`) e nunca é editada à mão. Unidades internas (ADR-0001): m, kN, kN·m, kN/m², MPa nos módulos e nas
resistências, kN/m³ nos pesos e nas molas de área. Eixos globais: X e Y horizontais, Z para cima.

Tipos de análise (graus de liberdade ativos em todos os nós):
- "plano": estrutura no plano XZ (UX, UZ, RY): pórtico plano, treliça, viga-parede, consolo. `deformacao_plana` troca o
  estado plano de tensão pelo de deformação (barragem, túnel, muro longo);
- "placa": laje ou grelha no plano XY (UZ, RX, RY);
- "espacial": os seis graus de liberdade.

Sólidos (`Solido`) são prismas extrudados de um contorno, só no modelo espacial e sem áreas junto (`malha_solidos`).

Uma área com `abertura = True` recorta as áreas do mesmo plano que a contêm (como no SAP2000).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields, replace
from itertools import combinations

import numpy as np

from estructo.geometria import secoes as gs
from estructo.normas import materiais_6118 as mt

PLANO, PLACA, ESPACIAL = "plano", "placa", "espacial"
TIPOS = {PLANO: "2D no plano XZ (pórtico e chapa)", PLACA: "2D no plano XY (laje e grelha)", ESPACIAL: "3D"}
GL = ("UX", "UY", "UZ", "RX", "RY", "RZ")
ATIVOS = {PLANO: (True, False, True, False, True, False), PLACA: (False, False, True, True, True, False),
          ESPACIAL: (True,) * 6}
LIVRE = (False,) * 6
ENGASTE = (True,) * 6
ARTICULADO = (True, True, True, False, False, False)
PERMANENTE, VARIAVEL = "permanente", "variável"
ELU, ELS = "ELU", "ELS"
FORMAS_BARRA = ("retangular", "circular", "T")
VERSAO_ARQUIVO = 1


class ModeloInvalido(ValueError):
    """O modelo não pode ser calculado; a mensagem diz o quê e onde."""


@dataclass
class Material:
    nome: str
    e: float                                   # MPa
    nu: float
    gama: float                                # kN/m³
    fck: float = 0.0                           # MPa; 0 = não é concreto

    @property
    def g(self) -> float:
        return self.e / (2.0 * (1.0 + self.nu))


def concreto(fck: float) -> Material:
    """Concreto da classe: Ecs (NBR 6118:2023, 8.2.8, granito) e ν = 0,2 (8.2.9); γ = 25 kN/m³ (8.2.2)."""
    return Material(f"C{fck:.0f}", round(mt.ecs(fck), 1), 0.2, 25.0, fck)


def aco() -> Material:
    """Aço estrutural: E = 200 GPa, ν = 0,3, γ = 77 kN/m³ (NBR 8800:2008, 4.5.2.9)."""
    return Material("Aço", 200000.0, 0.3, 77.0)


@dataclass
class SecaoBarra:
    nome: str
    material: str
    forma: str = "retangular"
    medidas: dict[str, float] = field(default_factory=lambda: {"b": 0.20, "h": 0.50})     # m, `geometria.secoes`

    def propriedades(self) -> gs.Propriedades:
        return gs.propriedades(self.forma, self.medidas)

    def areas_de_cortante(self) -> tuple[float, float]:
        """(Avy, Avz), m²: 5/6 do retângulo, 0,9 do círculo (Cowper, 1966, com ν = 0; os do SAP2000); no T, a alma na
        altura toda e 5/6 da mesa."""
        d = self.medidas
        if self.forma == "circular":
            return (0.9 * self.propriedades().area,) * 2
        if self.forma == "T":
            return 5 / 6 * d["bf"] * d["hf"], d["bw"] * d["h"]
        return (5 / 6 * d["b"] * d["h"],) * 2


@dataclass
class Espessura:
    nome: str
    material: str
    t: float                                   # m
    espessa: bool = False                      # placa com deformação por cortante (Reissner-Mindlin); False = Kirchhoff


@dataclass
class Ponto:
    id: int
    x: float
    y: float
    z: float
    vinculo: tuple[bool, ...] = LIVRE          # UX, UY, UZ, RX, RY, RZ presos
    molas: tuple[float, ...] = (0.0,) * 6      # kN/m e kN·m/rad

    @property
    def xyz(self) -> tuple[float, float, float]:
        return (self.x, self.y, self.z)


@dataclass
class Barra:
    id: int
    i: int
    j: int
    secao: str
    rotula_i: bool = False                     # momentos My e Mz liberados na ponta
    rotula_j: bool = False


@dataclass
class Area:
    id: int
    pontos: list[int]                          # contorno, em ordem
    espessura: str = ""
    abertura: bool = False
    mola: float = 0.0                          # kN/m³, apoio elástico na normal da área (Winkler)


BASE, TOPO, LADO = 0, 1, 2                     # faces do sólido: a do contorno desenhado, a oposta e, de 2 em diante, os lados


@dataclass
class Solido:
    """Prisma reto: o contorno (e os vazios que o atravessam) mais a altura, medida no eixo 3 do contorno (negativa = para o
    outro lado). O lado `LADO + k` sai do ponto k do contorno para o seguinte; depois deles, os lados dos vazios."""
    id: int
    pontos: list[int]
    altura: float                              # m
    material: str
    furos: list[list[int]] = field(default_factory=list)


@dataclass
class VinculoFace:
    """Os nós da face do sólido (só a parte à vista) presos nas translações marcadas; `mola` é apoio elástico normal."""
    solido: int
    face: int
    gl: tuple[bool, bool, bool] = (False, False, False)
    mola: float = 0.0                          # kN/m³


@dataclass
class VinculoLinha:
    """Todos os nós da malha no segmento entre dois pontos ficam presos nos GL marcados."""
    a: int
    b: int
    gl: tuple[bool, ...]


@dataclass
class Caso:
    nome: str
    tipo: str = PERMANENTE
    peso_proprio: float = 0.0                  # multiplicador do peso próprio (−Z)
    psi: tuple[float, float, float] = (0.7, 0.6, 0.4)   # ψ0, ψ1, ψ2 (NBR 8681:2003, tabela 6), só na variável


@dataclass
class CargaPonto:
    caso: str
    ponto: int
    f: tuple[float, ...]                       # Fx, Fy, Fz (kN), Mx, My, Mz (kN·m), globais


@dataclass
class CargaBarra:
    caso: str
    barra: int
    q: tuple[float, float, float]              # kN/m, global


@dataclass
class CargaArea:
    caso: str
    area: int
    q: tuple[float, float, float]              # kN/m², global


@dataclass
class CargaFace:
    """Carga uniforme na parte à vista de uma face de sólido."""
    caso: str
    solido: int
    face: int
    q: tuple[float, float, float]              # kN/m², global


@dataclass
class CargaLinha:
    """Carga linear no segmento entre dois pontos (borda ou linha de uma área), variando de `qa` a `qb`."""
    caso: str
    a: int
    b: int
    qa: tuple[float, float, float]             # kN/m, global
    qb: tuple[float, float, float]


@dataclass
class Hidrostatica:
    """Pressão γ·(nível − Z) abaixo do nível, zero acima. No 3D e na placa, sobre a área `area`, no sentido do eixo 3 dela, ou
    sobre a face `face` do sólido `solido`, para dentro dele; no plano X × Z, sobre a linha dos pontos `a` a `b`, com a largura de
    influência, empurrando para a direita de quem vai de `a` para `b`. `inverter` troca o sentido. Com `gama` = γ·K, é o empuxo de um solo."""
    caso: str
    nivel: float                               # m, cota Z
    gama: float = 10.0                         # kN/m³ (água, NBR 6120:2019)
    area: int = 0
    a: int = 0
    b: int = 0
    inverter: bool = False
    largura: float = 1.0                       # m, só na linha
    solido: int = 0
    face: int = LADO

    def pressao(self, z):
        """kN/m² na cota `z`."""
        return self.gama * np.maximum(self.nivel - np.asarray(z, float), 0.0)


@dataclass
class Armadura:
    """Barras de aço embutidas no concreto, retas de `p` a `q` (m): `n` barras de bitola `phi` na espessura da peça. Com
    `vezes` > 0, a linha repete-se a cada `passo` (estribos e armadura de pele). As pontas são coordenadas, não pontos do
    modelo, para a malha do concreto não depender do cobrimento."""
    id: int
    p: tuple[float, float, float]
    q: tuple[float, float, float]
    phi: float                                 # mm
    n: int = 2
    vezes: int = 0
    passo: tuple[float, float, float] = (0.0, 0.0, 0.0)


@dataclass
class ConcretoArmado:
    """Dados da análise pelos campos de tensão compatíveis (`csfm`): padrões da NBR 6118:2023, 12.4.1, 17.2.2 e 8.3."""
    gama_c: float = 1.4
    gama_s: float = 1.15
    alfa_c: float = 0.85
    fyk: float = 500.0                         # MPa
    ftk: float = 540.0
    eps_uk: float = 0.05
    enrijecimento: bool = True                 # enrijecimento à tração entre fissuras (TCM)
    arrancamento: bool = True                  # nas barras de taxa abaixo da crítica, o modelo de arrancamento (POM)


@dataclass
class Combinacao:
    nome: str
    tipo: str                                  # ELU ou ELS
    fatores: dict[str, float]


@dataclass
class Malha:
    tamanho: float = 0.25                      # m, lado máximo do elemento de área
    divisoes_barra: int = 8                    # trechos mínimos por barra (deformada, diagramas e massa dos modos; com o P-Δ, ao menos 8)


@dataclass
class Modelo:
    nome: str = "Modelo"
    tipo: str = PLANO
    deformacao_plana: bool = False
    cortante_barras: bool = True                # deformação por cortante das barras (Timoshenko)
    p_delta: bool = False                       # cada combinação em segunda ordem geométrica
    cortante_dos_medios: bool = False           # Q das placas pelos momentos médios nos nós, não por elemento (D-2652)
    materiais: list[Material] = field(default_factory=lambda: [concreto(30), aco()])
    secoes: list[SecaoBarra] = field(default_factory=lambda: [SecaoBarra("20 × 50", "C30")])
    espessuras: list[Espessura] = field(default_factory=lambda: [Espessura("e = 20 cm", "C30", 0.20)])
    pontos: list[Ponto] = field(default_factory=list)
    barras: list[Barra] = field(default_factory=list)
    areas: list[Area] = field(default_factory=list)
    solidos: list[Solido] = field(default_factory=list)
    vinculos_linha: list[VinculoLinha] = field(default_factory=list)
    vinculos_face: list[VinculoFace] = field(default_factory=list)
    casos: list[Caso] = field(default_factory=lambda: [Caso("Peso próprio", PERMANENTE, 1.0),
                                                        Caso("Permanente"), Caso("Variável", VARIAVEL)])
    cargas_ponto: list[CargaPonto] = field(default_factory=list)
    cargas_barra: list[CargaBarra] = field(default_factory=list)
    cargas_area: list[CargaArea] = field(default_factory=list)
    cargas_linha: list[CargaLinha] = field(default_factory=list)
    cargas_face: list[CargaFace] = field(default_factory=list)
    hidrostaticas: list[Hidrostatica] = field(default_factory=list)
    combinacoes: list[Combinacao] = field(default_factory=list)
    massa: dict[str, float] = field(default_factory=dict)       # caso → fator, para os modos; vazio = permanentes inteiros
    armaduras: list[Armadura] = field(default_factory=list)
    armado: ConcretoArmado = field(default_factory=ConcretoArmado)
    malha: Malha = field(default_factory=Malha)

    # ------------------------------------------------------------------ consultas
    def ponto(self, k: int) -> Ponto:
        return _por(self.pontos, "id", k, "ponto")

    def barra(self, k: int) -> Barra:
        return _por(self.barras, "id", k, "barra")

    def area(self, k: int) -> Area:
        return _por(self.areas, "id", k, "área")

    def solido(self, k: int) -> Solido:
        return _por(self.solidos, "id", k, "sólido")

    def prisma(self, s: Solido) -> tuple[np.ndarray, list[np.ndarray], np.ndarray]:
        """(contorno (n, 3), vazios, vetor da base ao topo) do sólido."""
        from estructo.mef.malha import eixos_da_area
        base, *furos = (np.array([self.ponto(k).xyz for k in c], float) for c in (s.pontos, *s.furos))
        return base, furos, s.altura * eixos_da_area(base, f"Sólido {s.id}", "")[2]

    def pontos_do_topo(self, s: Solido) -> list[int]:
        """Ids dos pontos do modelo sobre os vértices do topo (os que existem; nenhum se o contorno não fecha uma base plana)."""
        try:
            base, furos, d = self.prisma(s)
        except ModeloInvalido:
            return []
        alvo = np.concatenate([base, *furos]) + d
        return [p.id for p in self.pontos if np.abs(alvo - p.xyz).max(axis=1).min() <= 1e-4]

    def material(self, nome: str) -> Material:
        return _por(self.materiais, "nome", nome, "material")

    def secao(self, nome: str) -> SecaoBarra:
        return _por(self.secoes, "nome", nome, "seção")

    def espessura(self, nome: str) -> Espessura:
        return _por(self.espessuras, "nome", nome, "espessura")

    # ------------------------------------------------------------------ edição
    def ponto_em(self, xyz, tol: float = 1e-4) -> int:
        """O ponto que já está na posição, ou um novo."""
        for p in self.pontos:
            if max(abs(a - b) for a, b in zip(p.xyz, xyz)) <= tol:
                return p.id
        x, y, z = (float(v) for v in xyz)
        self.pontos.append(Ponto(_proximo(self.pontos), x, y, z))
        return self.pontos[-1].id

    def mover_ponto(self, k: int, xyz) -> None:
        """Muda a posição do ponto; o topo dos sólidos que têm nele um vértice da base vai junto. Recusa, sem mudar nada, o ponto do topo e
        a posição que tira a base do plano."""
        antes = {p.id: p.xyz for p in self.pontos}
        topos = {}
        for s in self.solidos:
            try:
                base, furos, d = self.prisma(s)
            except ModeloInvalido:                               # já estava torto no arquivo: não impede a mudança, que pode consertá-lo
                continue
            topos[s.id] = [next((p.id for p in self.pontos if max(abs(np.array(p.xyz) - v)) <= 1e-4), None)
                           for v in np.concatenate([base, *furos]) + d]
            if k in topos[s.id]:
                raise ModeloInvalido(f"o ponto {k} é do topo do sólido {s.id}: mova o ponto da base, que leva o do topo junto")

        def por(i, v) -> None:
            p = self.ponto(i)
            p.x, p.y, p.z = (float(c) for c in v)
        try:
            por(k, xyz)
            if any(max(abs(a - b) for a, b in zip(self.ponto(i).xyz, xyz)) <= 1e-4 for s in self.solidos
                   for c in (s.pontos, *s.furos) if k in c for i in c if i != k):
                raise ModeloInvalido(f"o ponto {k} cairia em cima de outro do mesmo sólido")
            bons = [s for s in self.solidos if s.id in topos]
            for _ in bons:                                       # um sólido em cima do outro: a mudança sobe por eles
                for s in bons:
                    base, furos, d = self.prisma(s)
                    for i, v in zip(topos[s.id], np.concatenate([base, *furos]) + d):
                        if i is not None:
                            por(i, v)
            for s in bons:
                self.prisma(s)
        except ModeloInvalido:
            for i, v in antes.items():
                por(i, v)
            raise

    def nova_barra(self, a, b, secao: str | None = None) -> Barra | None:
        i, j = self.ponto_em(a), self.ponto_em(b)
        if i == j or any({i, j} == {q.i, q.j} for q in self.barras):
            return None
        self.barras.append(Barra(_proximo(self.barras), i, j, secao or self.secoes[0].nome))
        return self.barras[-1]

    def nova_area(self, contorno, espessura: str | None = None, abertura: bool = False) -> Area | None:
        ids = list(dict.fromkeys(self.ponto_em(p) for p in contorno))
        if len(ids) < 3:
            return None
        self.areas.append(Area(_proximo(self.areas), ids, "" if abertura else espessura or self.espessuras[0].nome,
                               abertura))
        return self.areas[-1]

    def novo_solido(self, contorno, altura: float, material: str | None = None, furos=()) -> Solido | None:
        """O prisma e os pontos do topo dele, para apoiar, carregar e desenhar em cima."""
        ids, *vazios = ([*dict.fromkeys(self.ponto_em(p) for p in c)] for c in (contorno, *furos))
        if len(ids) < 3 or any(len(v) < 3 for v in vazios) or abs(altura) < 1e-3:
            return None
        s = Solido(_proximo(self.solidos), ids, float(altura), material or self.materiais[0].nome, vazios)
        base, vaz, d = self.prisma(s)
        for p in np.concatenate([base, *vaz]) + d:
            self.ponto_em(p)
        self.solidos.append(s)
        return s

    def extrudar(self, areas, altura: float) -> list[Solido]:
        """Troca cada área pelo prisma dela, com as aberturas que estão dentro dela e o material da espessura."""
        from estructo.mef import malha as mm
        novos, usadas = [], set()
        for a in [a for a in self.areas if a.id in set(areas) and not a.abertura]:
            f = mm._Face(a, np.array([self.ponto(k).xyz for k in a.pontos], float))
            furos = []
            for v in self.areas:
                if v.abertura:
                    c = np.array([self.ponto(k).xyz for k in v.pontos], float)
                    if f.no_plano(c).all() and f.dentro(f.local(c.mean(axis=0)))[0]:
                        furos.append(c)
                        usadas.add(v.id)
            s = self.novo_solido([self.ponto(k).xyz for k in a.pontos], altura, self.espessura(a.espessura).material, furos)
            if s is not None:
                novos.append(s)
                usadas.add(a.id)
        fica = {p for s in novos for c in (s.pontos, *s.furos) for p in c}
        guardados = [p for p in self.pontos if p.id in fica]
        self.apagar(areas=usadas)
        ja = {p.id for p in self.pontos}
        self.pontos = sorted(self.pontos + [p for p in guardados if p.id not in ja], key=lambda p: p.id)
        return novos

    def apagar(self, pontos=(), barras=(), areas=(), solidos=()) -> None:
        """Apaga os elementos, o que se apoia neles e os pontos que ficaram soltos por causa disso."""
        pontos, barras, areas, solidos = set(pontos), set(barras), set(areas), set(solidos)
        tocados = set(pontos)
        topos = {s.id: self.pontos_do_topo(s) for s in self.solidos}
        do_solido = {s.id: {p for c in (s.pontos, *s.furos) for p in c} for s in self.solidos}
        for k, base in do_solido.items():
            if k in solidos or base & pontos:
                solidos.add(k)
                tocados |= base | set(topos[k])
        for b in self.barras:
            if b.id in barras or {b.i, b.j} & pontos:
                barras.add(b.id)
                tocados |= {b.i, b.j}
        for a in self.areas:
            if a.id in areas or set(a.pontos) & pontos:
                areas.add(a.id)
                tocados |= set(a.pontos)
        self.barras = [b for b in self.barras if b.id not in barras]
        self.areas = [a for a in self.areas if a.id not in areas]
        self.solidos = [s for s in self.solidos if s.id not in solidos]
        usados = {p for b in self.barras for p in (b.i, b.j)} | {p for a in self.areas for p in a.pontos}
        usados |= {p for s in self.solidos for p in do_solido[s.id] | set(topos[s.id])}
        fora = {p for p in tocados if p in pontos or p not in usados}
        self.pontos = [p for p in self.pontos if p.id not in fora]
        self.vinculos_linha = [v for v in self.vinculos_linha if not {v.a, v.b} & fora]
        self.cargas_ponto = [c for c in self.cargas_ponto if c.ponto not in fora]
        self.cargas_linha = [c for c in self.cargas_linha if not {c.a, c.b} & fora]
        self.cargas_barra = [c for c in self.cargas_barra if c.barra not in barras]
        self.cargas_area = [c for c in self.cargas_area if c.area not in areas]
        self.hidrostaticas = [c for c in self.hidrostaticas if c.area not in areas and c.solido not in solidos
                              and not {c.a, c.b} & fora]
        self.cargas_face = [c for c in self.cargas_face if c.solido not in solidos]
        self.vinculos_face = [v for v in self.vinculos_face if v.solido not in solidos]

    def replicar(self, barras, areas, passo, vezes: int = 1, cargas: bool = True, apoios: bool = False,
                 solidos=()) -> None:
        """Copia barras, áreas e sólidos (ids) `vezes` vezes com o passo (m), com as cargas e os apoios quando pedido."""
        bs, ar = [b for b in self.barras if b.id in barras], [a for a in self.areas if a.id in areas]
        so = [s for s in self.solidos if s.id in solidos]
        pts = list(dict.fromkeys([p for b in bs for p in (b.i, b.j)] + [p for a in ar for p in a.pontos]
                                 + [p for s in so for c in (s.pontos, *s.furos, self.pontos_do_topo(s)) for p in c]))
        cp, cb = [c for c in self.cargas_ponto if c.ponto in pts], [c for c in self.cargas_barra if c.barra in barras]
        ca, cl = [c for c in self.cargas_area if c.area in areas], [c for c in self.cargas_linha if {c.a, c.b} <= set(pts)]
        ha = [c for c in self.hidrostaticas if c.area in areas]
        cf, hs, vf = ([x for x in lista if x.solido in solidos] for lista in (self.cargas_face, self.hidrostaticas, self.vinculos_face))
        hl = [c for c in self.hidrostaticas if c.a and {c.a, c.b} <= set(pts)]
        vl = [v for v in self.vinculos_linha if {v.a, v.b} <= set(pts)]
        aco = self._armaduras_das_areas(ar)
        for k in range(1, vezes + 1):
            novo = {p: self.ponto_em([x + k * d for x, d in zip(self.ponto(p).xyz, passo)]) for p in pts}
            for b in bs:
                n = self.nova_barra(self.ponto(novo[b.i]).xyz, self.ponto(novo[b.j]).xyz, b.secao)
                if n is not None:
                    n.rotula_i, n.rotula_j = b.rotula_i, b.rotula_j
                    if cargas:
                        self.cargas_barra += [replace(c, barra=n.id) for c in cb if c.barra == b.id]
            for a in ar:
                n = self.nova_area([self.ponto(novo[p]).xyz for p in a.pontos], a.espessura, a.abertura)
                if n is not None:
                    n.mola = a.mola if apoios else 0.0
                    if cargas:
                        self.cargas_area += [replace(c, area=n.id) for c in ca if c.area == a.id]
                        self.hidrostaticas += [replace(c, area=n.id) for c in ha if c.area == a.id]
            for s in so:
                n = Solido(_proximo(self.solidos), [novo[p] for p in s.pontos], s.altura, s.material, [[novo[p] for p in c] for c in s.furos])
                self.solidos.append(n)
                if cargas:
                    self.cargas_face += [replace(c, solido=n.id) for c in cf if c.solido == s.id]
                    self.hidrostaticas += [replace(c, solido=n.id) for c in hs if c.solido == s.id]
                if apoios:
                    self.vinculos_face += [replace(v, solido=n.id) for v in vf if v.solido == s.id]
            for a in aco:
                self.nova_armadura(*([x + k * d for x, d in zip(v, passo)] for v in (a.p, a.q)), a.phi, a.n, a.vezes, a.passo)
            if cargas:
                self.cargas_ponto += [replace(c, ponto=novo[c.ponto]) for c in cp]
                self.cargas_linha += [replace(c, a=novo[c.a], b=novo[c.b]) for c in cl]
                self.hidrostaticas += [replace(c, a=novo[c.a], b=novo[c.b]) for c in hl]
            if apoios:
                for p, q in novo.items():
                    self.ponto(q).vinculo, self.ponto(q).molas = self.ponto(p).vinculo, self.ponto(p).molas
                self.vinculos_linha += [VinculoLinha(novo[v.a], novo[v.b], v.gl) for v in vl]

    def _armaduras_das_areas(self, areas) -> list[Armadura]:
        """As armaduras do modelo 2D cuja primeira linha está toda dentro das áreas."""
        if not self.armaduras or not areas:
            return []
        from shapely import LineString, Polygon, union_all
        u = union_all([Polygon([(self.ponto(k).x, self.ponto(k).z) for k in a.pontos]) for a in areas if not a.abertura])
        u = u.buffer(0.001)
        return [a for a in self.armaduras if u.covers(LineString([(a.p[0], a.p[2]), (a.q[0], a.q[2])]))]

    def nova_armadura(self, p, q, phi: float, n: int = 2, vezes: int = 0, passo=(0.0, 0.0, 0.0)) -> Armadura | None:
        p, q = (tuple(float(v) for v in x) for x in (p, q))
        if max(abs(a - b) for a, b in zip(p, q)) < 1e-4:
            return None
        self.armaduras.append(Armadura(_proximo(self.armaduras), p, q, float(phi), int(n), int(vezes), tuple(passo)))
        return self.armaduras[-1]

    def apagar_caso(self, nome: str) -> None:
        self.casos = [c for c in self.casos if c.nome != nome]
        for lista in CARGAS:
            setattr(self, lista, [c for c in getattr(self, lista) if c.caso != nome])
        for c in self.combinacoes:
            c.fatores.pop(nome, None)
        self.massa.pop(nome, None)

    def renomear_caso(self, antigo: str, novo: str) -> None:
        if antigo == novo:
            return
        if any(c.nome == novo for c in self.casos):
            raise ModeloInvalido(f"já existe um caso «{novo}»")
        for c in self.casos:
            if c.nome == antigo:
                c.nome = novo
        for lista in CARGAS:
            for c in getattr(self, lista):
                if c.caso == antigo:
                    c.caso = novo
        for c in self.combinacoes:
            c.fatores = {novo if k == antigo else k: v for k, v in c.fatores.items()}
        self.massa = {novo if k == antigo else k: v for k, v in self.massa.items()}

    # ------------------------------------------------------------------ arquivo
    def para_texto(self) -> str:
        return json.dumps({"estructo_mef": VERSAO_ARQUIVO, "modelo": asdict(self)}, ensure_ascii=False, indent=1)

    @classmethod
    def de_texto(cls, texto: str) -> "Modelo":
        try:
            bruto = json.loads(texto)
            if bruto["estructo_mef"] > VERSAO_ARQUIVO:
                raise ModeloInvalido("arquivo de uma versão mais nova do Estructo")
            d = dict(bruto["modelo"])
            for nome, tipo in _LISTAS.items():
                d[nome] = [_objeto(tipo, item) for item in d.get(nome, [])]
            d["malha"] = _objeto(Malha, d.get("malha", {}))
            # o arquivo de antes do arrancamento abre como foi calculado, sem ele
            d["armado"] = _objeto(ConcretoArmado, {"arrancamento": False, **d["armado"]} if d.get("armado") else {})
            return _objeto(cls, d)
        except (KeyError, TypeError, AttributeError, json.JSONDecodeError) as erro:
            raise ModeloInvalido("o arquivo não é um modelo de elementos finitos do Estructo") from erro


CARGAS = ("cargas_ponto", "cargas_barra", "cargas_area", "cargas_linha", "cargas_face", "hidrostaticas")
_LISTAS = {"materiais": Material, "secoes": SecaoBarra, "espessuras": Espessura, "pontos": Ponto, "barras": Barra,
           "areas": Area, "vinculos_linha": VinculoLinha, "casos": Caso, "cargas_ponto": CargaPonto,
           "cargas_barra": CargaBarra, "cargas_area": CargaArea, "cargas_linha": CargaLinha,
           "cargas_face": CargaFace, "hidrostaticas": Hidrostatica, "solidos": Solido, "vinculos_face": VinculoFace,
           "combinacoes": Combinacao,
           "armaduras": Armadura}
_TUPLAS = ("vinculo", "molas", "gl", "psi", "f", "p", "q", "qa", "qb", "passo")


def _objeto(tipo, d: dict):
    nomes = {f.name for f in fields(tipo)}
    return tipo(**{k: tuple(v) if k in _TUPLAS else v for k, v in d.items() if k in nomes})


def _por(lista, atributo: str, valor, nome: str):
    for x in lista:
        if getattr(x, atributo) == valor:
            return x
    raise ModeloInvalido(f"{nome} {valor} não existe no modelo")


def _proximo(lista) -> int:
    return max((x.id for x in lista), default=0) + 1


def combinacoes_nbr8681(casos: list[Caso], gama_g: float = 1.4, gama_q: float = 1.4,
                        gama_g_favoravel: float = 1.0) -> list[Combinacao]:
    """Combinações últimas normais (NBR 8681:2003, 5.1.3.1) e as de serviço quase permanentes, frequentes e raras (5.1.5).
    A permanente entra desfavorável e favorável; cada variável, como principal e como secundária; e, como a variável
    só entra onde é desfavorável, há uma combinação para cada grupo de variáveis (com todas, sem uma, sem nenhuma)."""
    perm = [c.nome for c in casos if c.tipo == PERMANENTE]
    var = [c for c in casos if c.tipo == VARIAVEL]
    grupos = [g for k in range(len(var), 0, -1) for g in combinations(var, k)]
    saida: list[Combinacao] = []
    vistos: set = set()

    def por(nome: str, tipo: str, gg: float, grupo=(), principal: Caso | None = None, fp: float = 0.0, k: int = 0,
            gq: float = 1.0) -> None:
        f = {n: gg for n in perm}
        for c in grupo:
            f[c.nome] = round(gq * (fp if c is principal else c.psi[k]), 6)
        f = {n: v for n, v in f.items() if v}
        chave = (tipo, frozenset(f.items()))
        if f and chave not in vistos:
            vistos.add(chave)
            saida.append(Combinacao(nome or f"ELU {len(saida) + 1}", tipo, f))

    def sem(grupo) -> str:
        fora = [c.nome for c in var if c not in grupo]
        return f" sem {', '.join(fora)}" if fora else ""

    for gg in dict.fromkeys((gama_g, gama_g_favoravel)):
        for g in grupos:
            for c in g:
                por("", ELU, gg, g, c, 1.0, 0, gama_q)
        por("", ELU, gg)
    for g in grupos:
        por("ELS quase permanente" + sem(g), ELS, 1.0, g, None, 0.0, 2)
    for g in grupos:
        for c in g:
            por(f"ELS frequente ({c.nome})" + sem(g), ELS, 1.0, g, c, c.psi[1], 2)
    for g in grupos:
        for c in g:
            por(f"ELS rara ({c.nome})" + sem(g), ELS, 1.0, g, c, 1.0, 1)
    por("ELS só permanentes" if var else "ELS quase permanente", ELS, 1.0)
    return saida
