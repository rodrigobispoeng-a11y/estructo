"""Q.9a: solução de barras do bloco retangular no modelo de armação do escritório. Sem Qt.

O detalhe segue o modelo de armação de blocos enviado pelo Eng. Rodrigo em 14/11/2026 (DXF do escritório, guardado só
na pasta privada do projeto, nunca no repositório). As famílias de barras e a numeração são as do modelo:

- N pele: armadura horizontal das faces laterais em pares de U que se traspassam (quantidade "2xn", n camadas);
- malha superior em U com as pernas para baixo, nas duas direções (a de baixo uma barra mais curta);
- malha inferior em U com as pernas para cima, nas duas direções (peça igual nas duas: mesma marca);
- faixas sobre as estacas: a área inteira de cada tirante em barras na faixa de largura 1,2·φ da estaca (NBR
  6118:2023, 22.7.4.1.1), numa camada e com a menor bitola que caiba; a malha de distribuição (22.7.4.1.2) não é
  abatida (leitura conservadora, D-249);
- arranque do pilar (barras retas) e estribos do arranque, quando a frente de pilares os informa.

Regras de medida deduzidas do modelo (provisórias, D-249; ficam nos `Parametros`, todas em cm):
- trecho reto das malhas = lado do bloco − 2·cobrimento;
- perna da malha inferior = h/2 − cobrimento;
- perna da malha superior de cima (barras paralelas a y) = h − cobrimento − pé, com o pé = embutimento + 2 cm acima da
  face inferior; a de baixo (paralelas a x) fica ⌈φ⌉ mais curta;
- pele: trecho reto = lado − 2·cobrimento + 2; pernas = (outro lado − 2·cobrimento + 2 + ℓ0)/2 com ℓ0 = 40·φ;
  camadas = ⌊(h − embutimento − cobrimento)/s⌋ + 1;
- número de barras de uma malha = ⌊trecho/s⌋ + 1 (como o modelo: 127/25 → 6 barras).
Quantidades: malha inferior para a distribuição (22.7.4.1.2) e as faixas; malha superior e pele para a armadura das
faces por metro (Q.6b, Araújo 2012). Bitola mínima e espaçamento máximo também vêm do modelo (∅10 C/25 embaixo, ∅6,3
C/20 em cima e na pele). Trechos retos arredondados para cima e pernas ao cm mais próximo (meio para cima).

Opção `folgas_3d` (D-384; ligada como padrão pelo Eng. Rodrigo em 23/11/2026, critério blocos_folgas_3d; desligada,
o detalhe volta aos comprimentos do modelo do escritório): as recomendações do
editor para o detalhe não ter choque de barras no 3D. Camada "de fora" de cada malha é a mais perto da face (inferior:
a paralela a x; superior: a paralela a y); D é o pino de dobramento da camada de fora (NBR 6118:2023, Tabela 9.1).
1. pele por fora das malhas, com o cobrimento até ela: reto da pele = lado − 2c; as malhas entram ø_pele (reto =
   lado − 2c − 2ø_pele, distribuição a partir de c + ø_pele da face);
2. a camada de dentro se distribui depois da dobra da de fora: largura da distribuição = lado − 2·(c + ø_pele + ø_fora
   + D_fora/2);
   2b. na superior x, a regra 2 parte da dobra da superior y já recuada pela regra 3: borda = (lado_y − reto_sup_y)/2 +
   ø_sup_y + D_sup_y/2, com o reto ao cm para baixo;
3. a superior recua de cada lado ø_inf + D_inf/2 + ø_sup em relação à inferior paralela, e a perna da de cima vai até
   a face de cima da 2ª camada inferior: perna = h − c − emb − ø_inf_x − ø_inf_y (a de baixo ⌈ø⌉ mais curta).
   3b. a superior se distribui depois da dobra da inferior da outra direção: largura = lado − 2·(c + ø_pele + ø_inf +
   D_inf/2), somando na superior x a folga ah = máx(2 cm; ø; 1,2·dmáx) entre as pernas dela e as da inferior y no canto
   (NBR 6118:2023, 18.3.2.2); na camada de dentro vale a mais estreita entre essa e a da regra 2;
4. nas regras 2, 3 e 3b, ø e D da inferior são os da maior bitola da direção (malha e faixas sobre as estacas);
5. faixa sobre as estacas: as barras vão nos vãos da malha da mesma camada, então a bitola é a menor que cabe junto
   com as ⌊largura/s_real⌋ + 1 barras da malha que podem cair na faixa;
Com a opção ligada, retos das malhas e das faixas e perna da superior vão ao cm para baixo (como a D-382), e a contagem
usa a largura real: n = ⌈largura/s⌉ + 1, espaçamento real ≤ s. As áreas pedidas das malhas superiores continuam pela
largura lado − 2c (a mesma do modelo).

Recusa: bloco que não é retângulo de lados paralelos a x e y, e tirante inferior fora das direções x e y (o detalhe
automático dessas formas é outro item).
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field, replace
from types import SimpleNamespace

from estructo.concreto import ancoragem as anc
from estructo.desenho import barra as br
from estructo.desenho import ferros
from estructo.desenho import tabela_aco
from estructo.fundacoes.blocos.contrato import Bloco
from estructo.fundacoes.blocos.reacoes import ForaDoDominio

FAIXA_SOBRE_DIAMETRO = 1.2          # NBR 6118:2023, 22.7.4.1.1
# D-480 (Eng. Rodrigo, 22/11/2026: «diminui o espaçamento entre as barras nesse caso para que elas caibam dentro do
# diâmetro da estaca e fiquem um pouco para dentro; só deixe os ferros fora do diâmetro da estaca quando tiver muitas
# barras»): largura da faixa no desenho, das faces de fora das barras de ponta, quando as barras cabem nela
FAIXA_DENTRO_DIAMETRO = 0.8
DMAX_AGREGADO = 1.9                 # cm, brita 1 (hipótese até vir dos critérios)
# espaço livre mínimo entre as faces das barras, horizontal e vertical, cm: 2,5 em vez dos 2 da NBR 6118:2023 18.3.2.2
# (Eng. Rodrigo, 21/11/2026: «sempre mantenha no mínimo 2,5 cm entre as faces das barras»)
LIVRE_MIN = 2.5
FYK = {"50A": 500.0, "60B": 600.0, "60A": 600.0}   # MPa


def lb_tirante_cm(fck: float, phi_mm: float, aco: str) -> float:
    """ℓb (cm) dos tirantes e das pernas «como no TQS» (D-435): NBR 6118:2023 9.4.2.4, boa aderência e η1 = 2,25 (a
    hipótese de antes), fbd de 9.3.2.1 pelo ponto único `concreto.ancoragem` (otimização, item 5): ℓb =
    (φ/4)·(fyd/fbd) ≥ 25φ, com fyd = fyk/1,15, η3 de 9.3.2.1 e o fct,m da 2023 acima de C50. A conta local de antes não
    tinha o piso de 25φ, o η3 (φ ≥ 32) nem o fct,m acima de C50; até C45 e φ < 32 o valor é o mesmo."""
    fbd = anc.fbd_eta1(fck, phi_mm, 2.25, True)
    return max(phi_mm / 4.0 * (FYK[aco] / 1.15) / fbd, 25.0 * phi_mm) / 10.0
# o arranjo do modelo de 14/11 (`armar`, blocos fora da D-429 e da D-433) segue com 2 cm até ser refeito (D-434)
LIVRE_MIN_MODELO_14_11 = 2.0
MIN_AS = 1e-3                       # cm²: tirante com área menor é resíduo numérico


@dataclass(frozen=True)
class Parametros:
    bitolas: tuple[float, ...] = (6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 25.0)     # mm, CA-50 (NBR 7480)
    bitola_min_inferior: float = 10.0
    s_max_inferior: int = 25            # cm
    bitola_min_superior: float = 6.3
    s_max_superior: int = 20
    bitola_min_pele: float = 6.3
    s_max_pele: int = 20
    s_min: int = 10
    folga_livre_min: float = 2.5        # cm, D-2071: folga livre mínima entre barras abaixo de s_min (18.3.2.2)
    pe_superior: float = 2.0            # cm acima do embutimento: ponta das pernas da malha superior (D-249)
    folga_pele: float = 2.0             # cm a mais no trecho reto da pele (D-249)
    traspasse_pele: float = 40.0        # ℓ0 = 40·φ entre os dois U da pele (D-249)
    aco: str = "50A"
    folgas_3d: bool = True              # D-384: folgas do detalhe sem choque de barras (Eng. Rodrigo, 23/11/2026: padrão)
    # perna do tirante do bloco maior «como no TQS» (Eng. Rodrigo, 21/11/2026; D-435): fator·ℓb, contado da face de fora
    # da estaca da ponta; 1,4 reproduz as pernas do B10 da prancha 006 (121 com ø25, 73 com ø16, fck 25)
    fator_ancoragem_tirante: float = 1.4
    # critério do TQS «Altura da dobra da armadura principal» (Eng. Rodrigo, 21/11/2026): "diminui bitola" (opção 1,
    # padrão: a bitola desce até a ancoragem caber na altura) ou "corta dobra" (opção 2: a bitola fica e a dobra é
    # cortada na altura útil)
    altura_dobra_tirante: str = "diminui bitola"
    # D-480 (Eng. Rodrigo, 22/11/2026: «adicione uma quantidade mínima de barras de tirantes sobre as estacas (mínimo 3
    # barras) mesmo que isso diminua a bitola (mas não inferior a 8 mm)»): no arranjo do B10, cada faixa com pelo menos
    # `barras_min_tirante` barras; a bitola desce até `bitola_min_tirante` para isso
    barras_min_tirante: int = 3
    bitola_min_tirante: float = 8.0
    # critérios do TQS «Igualar armaduras das direções x e y (blocos "quadrados")» e «Diferença máxima entre dimensões
    # p/ considerar o bloco quadrado» (Eng. Rodrigo, 21/11/2026: Sim e 9 cm no modelo do escritório)
    igualar_quadrado: bool = True
    dif_quadrado_cm: float = 9.0


@dataclass(frozen=True)
class Faixa:
    direcao: str                        # "x" (barras paralelas a x) ou "y"
    posicao: float                      # m, coordenada transversal do tirante (y para "x", x para "y")
    as_cm2: float                       # área do tirante


@dataclass(frozen=True)
class Lado:
    """Tirante inferior tracionado entre duas estacas fora das direções x e y (D-481): a linha (m) e a área (cm²)."""
    xa: float
    ya: float
    xb: float
    yb: float
    as_cm2: float


@dataclass(frozen=True)
class Arranque:
    quantidade: int
    bitola: float                       # mm
    comprimento_cm: int


@dataclass(frozen=True)
class EstriboArranque:
    quantidade: int
    bitola: float
    espacamento_cm: int
    comprimento_cm: int


@dataclass(frozen=True)
class Suspensao:
    """Q.9c3 (D-696): barra de suspensão da estaca tracionada da treliça B3 (Q.5d): As = T/fyd (cm², a maior das
    combinações), da cabeça da estaca até o topo do bloco."""
    estaca: str
    x: float
    y: float
    diametro: float                     # m
    as_cm2: float


def suspensoes_da_trelica(trelica, bloco: Bloco | None) -> dict[str, float]:
    """Q.9c3: estaca → As (cm²) das barras de suspensão tracionadas da treliça (As = T/fyd, B3)."""
    nos = trelica.modelo.nos
    saida: dict[str, float] = {}
    for b in trelica.barras:
        if b.barra.tipo != "suspensao" or b.forca <= 0 or 1e4 * b.as_nec < MIN_AS:
            continue
        no = next(n for n in (nos[b.barra.i], nos[b.barra.j]) if n.tipo == "estaca")
        saida[no.dono] = max(saida.get(no.dono, 0.0), 1e4 * b.as_nec)
    return saida


def _arranque_sem_barra(trelica, b) -> bool:
    """Arranque tracionado sem a barra do pilar dimensionada (nó do pilar com bitola 0): a força é provisória e nenhuma
    peça do bloco a leva (Q.5d3). Com a barra do pilar, a armadura do pilar leva a tração e o `nos.verificar` confere a
    ancoragem dela no bloco (Q.9c3)."""
    nos = trelica.modelo.nos
    return all(getattr(nos[k], "bitola", 0) <= 0 for k in (b.barra.i, b.barra.j))


@dataclass(frozen=True)
class TiranteSuperior:
    """Q.9c1 (D-668): tirante superior da treliça B3 numa direção das barras (x ou y). `as_cm2`: a maior soma, num
    corte perpendicular à direção, das componentes das áreas dos tirantes superiores tracionados que o atravessam
    (As = T/fyd), como `secoes_uniformes`; `faixa`: largura (m) em que as barras da malha superior contam para ele, a
    menor dimensão, perpendicular à direção, das seções (pilar ou estaca) em que esses tirantes chegam mais a altura
    útil d (D-668 item 1, Eng. Rodrigo, 27/11/2026), no máximo a dimensão do bloco."""
    direcao: str
    as_cm2: float
    faixa: float


def as_superior_total(nec: "Necessidades", d: str, largura_cm: float) -> float:
    """cm², total na largura `largura_cm` da armadura superior de barras paralelas a `d`: a do bloco flexível (Q.7) e
    a do tirante superior (Q.9c1, D-668), esta com a mesma taxa por metro na largura toda que a faixa precisa:
    As·largura/faixa (nunca menos que As)."""
    base = nec.as_superior_x if d == "x" else nec.as_superior_y
    for t in nec.superiores:
        if t.direcao == d and t.as_cm2 > 0:
            base = max(base, t.as_cm2 * max(1.0, largura_cm / (100.0 * t.faixa)))
    return base


@dataclass(frozen=True)
class Necessidades:
    as_dist_x: float = 0.0              # cm², malha inferior de barras paralelas a x (total na largura)
    as_dist_y: float = 0.0
    faixas: tuple[Faixa, ...] = ()
    as_face: float = 0.0                # cm²/m, faces laterais e topo
    # cm², malha uniforme do fundo dos blocos fora de grade (D-437): a maior soma, num corte perpendicular à direção,
    # das componentes dos tirantes que o atravessam (`secoes_uniformes`)
    as_uniforme_x: float = 0.0
    as_uniforme_y: float = 0.0
    arranque: Arranque | None = None
    estribos: EstriboArranque | None = None
    avisos: tuple[str, ...] = ()
    # D-481: os tirantes por linha de estacas em qualquer direção (blocos de contorno não retangular)
    lados: tuple[Lado, ...] = ()
    # Q.7 (D-650): cm², armadura superior pelo momento negativo do bloco flexível (barras paralelas a x / a y, total na
    # largura); no bloco maior vai no ∩ de cima da gaiola
    as_superior_x: float = 0.0
    as_superior_y: float = 0.0
    flexivel: bool = False              # Q.7: armação pelo bloco flexível (malha uniforme no fundo, D-650)
    # Q.9c1 (D-668): tirantes superiores tracionados da treliça, por direção das barras (`TiranteSuperior`)
    superiores: tuple = ()
    # Q.9c3 (D-696): suspensão das estacas tracionadas (`Suspensao`), a maior das combinações por estaca
    suspensoes: tuple = ()


@dataclass(frozen=True)
class Peca:
    familia: str                        # "pele", "superior x", "inferior x", "faixa x" etc.
    bitola: float                       # mm
    quantidade: int
    espacamento_cm: int | None
    trechos: tuple[int, ...]            # cm: perna, reto, perna (U) ou só o reto
    grupos: int = 1
    marca: int = 0
    posicao: float | None = None        # m, faixas: coordenada transversal do tirante
    camadas: int = 1                    # faixas: 1 ou 2 camadas (Q.9f5, pranchas 006/007)
    camada: int = 1                     # faixas em 2 camadas: 1 (de baixo, U de fora) ou 2 (de cima, U de dentro)
    # D-429 (bloco de 2 estacas, prancha 007): peças fechadas (anel da pele, estribo) têm as medidas em `trechos`
    # (a × b) e o comprimento de corte, com os ganchos, aqui
    comprimento: int | None = None
    # D-481 (blocos de contorno não retangular): peça de comprimento variável («C=VAR», N1A, N1B… do modelo do
    # escritório) com o trecho reto de cada barra, na ordem da distribuição; `trechos` leva o maior. `linha`: o eixo do
    # tirante sobre os lados do polígono das estacas, (xa, ya, xb, yb) em m, e `nivel` a camada dele (1 = sobre a malha)
    variaveis: tuple[int, ...] = ()
    linha: tuple[float, float, float, float] | None = None
    nivel: int = 1
    # cinta do bloco poligonal em duas barras abertas transpassadas (pedido do Eng. Rodrigo, 22/11/2026): os índices
    # dos lados do contorno (anti-horário) que a barra percorre, em ordem; vazio = anel fechado
    lados: tuple[int, ...] = ()
    # P.15d2: cm² que o dimensionamento pediu às `quantidade` barras da peça (de um dos `grupos`; no estribo, por ramo).
    # None = peça construtiva ou de partida, sem exigência. Não vai ao documento com as peças: vai em `exigido`
    as_req: float | None = None

    @property
    def comprimentos_cm(self) -> tuple[int, ...]:
        """Comprimento de cada barra: o mesmo para todas, ou o da barra de comprimento variável (D-481)."""
        if self.variaveis:
            return tuple(self.trechos[0] + r + self.trechos[-1] for r in self.variaveis)
        return (self.comprimento_cm,)

    @property
    def comprimento_cm(self) -> int:
        """cm. Peça variável (D-481): a média das barras, para cima, na tabela de ferros (a tabela do escritório só
        tem uma linha por marca; o comprimento total da marca não fica menor que a soma das barras)."""
        if self.variaveis:
            return int(math.ceil(sum(self.comprimentos_cm) / len(self.variaveis) - 1e-9))
        return self.comprimento if self.comprimento is not None else sum(self.trechos)


@dataclass(frozen=True)
class ArmacaoBloco:
    bloco: str
    pecas: tuple[Peca, ...]
    avisos: tuple[str, ...] = field(default_factory=tuple)
    folgas_3d: bool = False             # D-384: gerada com as folgas do 3D (o editor lê do documento de desenho)

    def posicoes(self, aco: str = "50A") -> list[ferros.Posicao]:
        """Uma posição por marca (peças iguais somadas), para a tabela de ferros."""
        por_marca: dict[int, list[Peca]] = {}
        for p in self.pecas:
            por_marca.setdefault(p.marca, []).append(p)
        saida = []
        for m, ps in sorted(por_marca.items()):
            p = ps[0]
            aco_p = aco if any(abs(p.bitola - b) < 1e-6 for b in ferros.BITOLAS[aco]) else "60A"
            esp = {q.espacamento_cm for q in ps}
            saida.append(ferros.Posicao(self.bloco, m, aco_p, p.bitola, sum(q.quantidade * q.grupos for q in ps),
                                        p.comprimento_cm, espacamento_cm=esp.pop() if len(esp) == 1 else None))
        return saida


def pecas_para_dict(arm: ArmacaoBloco) -> list[dict]:
    """As peças para `aplicacao["pecas"]` do documento, sem o As pedido (`exigencias` o leva por marca)."""
    saida = [asdict(p) for p in arm.pecas]
    for d in saida:
        d.pop("as_req")
    return saida


_NA_CONFERENCIA = {"anel pele": "pele", "faixa x": "tirante x", "faixa y": "tirante y", "tirante lado": "tirante",
                   "inferior x": "malha inferior x", "inferior y": "malha inferior y", "superior x": "malha superior x",
                   "superior y": "malha superior y", "estribo transversal": "estribos (por ramo)",
                   "estribo horizontal": "estribos horizontais (por ramo)"}


def exigencias(arm: ArmacaoBloco) -> dict:
    """P.15d2: {"N<marca>": {"req", "combinacao", "descricao"}} para a conferência adotada × calculada do editor
    (`aplicacoes.conferencia_armadura`). A marca pode reunir peças diferentes (faixas iguais em linhas diferentes, as duas
    direções da malha): cada barra leva no mínimo As/n da peça mais exigida, e a exigência da marca é essa parcela vezes todas
    as barras dela. Peça sem exigência não entra."""
    por_marca: dict[int, list[Peca]] = {}
    for p in arm.pecas:
        por_marca.setdefault(p.marca, []).append(p)
    saida = {}
    for m, ps in sorted(por_marca.items()):
        por_barra = max((p.as_req / p.quantidade for p in ps if p.as_req and p.as_req > MIN_AS and p.quantidade), default=0.0)
        if por_barra > 0:
            familias = " e ".join(dict.fromkeys(_NA_CONFERENCIA.get(p.familia, p.familia) for p in ps))
            saida[f"N{m}"] = {"req": float(por_barra * sum(p.quantidade * p.grupos for p in ps)), "combinacao": "",
                              "descricao": f"N{m}, {familias}"}
    return saida


def tabela(arm: ArmacaoBloco, origem, escala: float, perdas: float = ferros.PERDAS_PADRAO
           ) -> tabela_aco.DesenhoTabela:
    """Tabela de ferros e resumo de aço pelo módulo único `desenho.tabela_aco` (modelo do escritório)."""
    pos = arm.posicoes()
    blocos = [(arm.bloco, ferros.tabela_ferros(pos))]
    return tabela_aco.desenho(blocos, ferros.resumo_aco(pos, perdas), origem, escala)


def necessidades(res, arranque: Arranque | None = None, estribos: EstriboArranque | None = None,
                 mult_malha: float = 1.0, pilares_de_aco: bool = False) -> Necessidades:
    """Envoltória das combinações do `calculo.ResultadoBloco`: distribuição (Q.6a), tirantes inferiores tracionados
    (B3, As = T/fyd) agrupados por linha em x ou y (a maior área de cada linha), armadura das faces (Q.6b).
    `mult_malha` (D-705, critério blocos_mult_malha): multiplica o As da malha uniforme que vem da treliça (D-437).
    `pilares_de_aco` (D-3146): a tração do pilar vai aos chumbadores, e não a barras de arranque; o bloco detalha com aviso."""
    if res.erro_reacoes:
        raise ForaDoDominio(f"sem reações, sem detalhe: {res.erro_reacoes}")
    falhas = [f"{c.combinacao} ({c.erro})" for c in res.combinacoes
              if c.erro or c.trelica is None or c.complementares is None]
    if falhas or not res.combinacoes:
        raise ForaDoDominio("combinação sem treliça ou sem armaduras complementares, a envoltória ficaria incompleta: "
                            + ("; ".join(falhas) or "nenhuma combinação"))
    dist_x = dist_y = face = uni_x = uni_y = 0.0
    linhas: dict[tuple[str, float], float] = {}
    lados: dict[tuple, Lado] = {}
    sups: dict[tuple, TiranteSuperior] = {}
    susp: dict[str, float] = {}
    avisos: set[str] = set()
    for c in res.combinacoes:
        if c.complementares.suspensao_exigida:
            avisos.add("armadura de suspensão exigida (22.7.4.1.3): quantidade pendente da D-241, não detalhada")
        ax, ay = tirantes_dos_arranques(c.trelica)              # D-2072: somados à distribuição da combinação
        dist_x = max(dist_x, 1e4 * c.complementares.as_dist_x + ax)
        dist_y = max(dist_y, 1e4 * c.complementares.as_dist_y + ay)
        if ax or ay:
            avisos.add("tirantes diagonais da base dos arranques levados pela malha inferior, decompostos em x e y "
                       "(D-2072)")
        face = max(face, 1e4 * c.complementares.pele.as_face)
        for t in tirantes_superiores(c.trelica, getattr(res, "bloco", None)):
            k = (t.direcao,)
            if k not in sups or t.as_cm2 > sups[k].as_cm2 or (t.as_cm2 == sups[k].as_cm2 and t.faixa < sups[k].faixa):
                sups[k] = t
        for est, a_s in suspensoes_da_trelica(c.trelica, getattr(res, "bloco", None)).items():
            susp[est] = max(susp.get(est, 0.0), a_s)
        for b in c.trelica.barras:
            if b.forca > 0 and 1e4 * b.as_nec >= MIN_AS and b.barra.tipo == "arranque" \
                    and _arranque_sem_barra(c.trelica, b):
                if pilares_de_aco:
                    avisos.add("pilar de aço tracionado: a tração vai às barras do pedestal ou aos chumbadores, não dimensionados aqui; a ancoragem "
                               "no bloco fica por conferir (D-3146)")
                    continue
                raise ForaDoDominio(f"arranque tracionado na combinação {c.combinacao} sem a armadura do pilar "
                                    "dimensionada: o detalhe automático precisa das barras do pilar (Q.5d3)")
        for chave, a in linhas_tirantes(c.trelica).items():
            linhas[chave] = max(linhas.get(chave, 0.0), a)
        ux, uy = secoes_uniformes(c.trelica)
        uni_x, uni_y = max(uni_x, mult_malha * ux), max(uni_y, mult_malha * uy)
        for chave, lado in lados_tirantes(c.trelica).items():
            if chave not in lados or lado.as_cm2 > lados[chave].as_cm2:
                lados[chave] = lado
    faixas = tuple(Faixa(d, p, a) for (d, p), a in sorted(linhas.items()))
    for k, a in sorted(susp.items()):
        avisos.add(f"estaca {k} tracionada: a armadura da estaca sobe até o topo do bloco com gancho e leva a "
                   f"suspensão, As ≥ {a:.2f} cm² (D-696)")
    if sups:
        avisos.add("tirante superior armado pela malha superior com a taxa da faixa do pilar + d na largura toda "
                   "(D-668)")
    return Necessidades(dist_x, dist_y, faixas, face, uni_x, uni_y, arranque, estribos, tuple(sorted(avisos)),
                        tuple(lados[k] for k in sorted(lados)), superiores=tuple(sups[k] for k in sorted(sups)),
                        suspensoes=_suspensoes(res, susp))


def _suspensoes(res, susp: dict[str, float]) -> tuple[Suspensao, ...]:
    """D-696 (Eng. Rodrigo, 28/11/2026: «só a espera da estaca»): sem peça no bloco; a armadura da estaca sobe até o
    topo com gancho e leva a suspensão (o aviso dá a área pedida, a ancoragem é a do `nos.verificar`)."""
    if not susp:
        return ()
    estacas = {e.id: e for e in res.bloco.estacas}
    return tuple(Suspensao(k, estacas[k].x, estacas[k].y, estacas[k].diametro, a) for k, a in sorted(susp.items()))


def lados_tirantes(trelica) -> dict[tuple, Lado]:
    """D-481: tirantes inferiores tracionados agrupados por reta (as colineares juntas), em qualquer direção: chave
    (ângulo em graus de 0 a 180, distância da reta à origem, ambos arredondados) → `Lado` das estacas extremas da reta,
    com a maior área (cm², B3 As = T/fyd) dos trechos dela."""
    nos = trelica.modelo.nos
    saida: dict[tuple, Lado] = {}
    for b in trelica.barras:
        if b.barra.tipo != "tirante" or b.forca <= 0 or 1e4 * b.as_nec < MIN_AS:
            continue
        (xi, yi, _), (xj, yj, _) = nos[b.barra.i].xyz, nos[b.barra.j].xyz
        comp = math.hypot(xj - xi, yj - yi)
        if comp < 1e-9:
            continue
        ang = math.degrees(math.atan2(yj - yi, xj - xi)) % 180.0
        if ang > 180.0 - 1e-6:
            ang = 0.0
        ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        dist = -uy * xi + ux * yi
        chave = (round(ang, 3), round(dist, 4))
        pts = [(xi, yi), (xj, yj)]
        a = 1e4 * b.as_nec
        if chave in saida:
            v = saida[chave]
            pts += [(v.xa, v.ya), (v.xb, v.yb)]
            a = max(a, v.as_cm2)
        pts.sort(key=lambda p: p[0] * ux + p[1] * uy)
        saida[chave] = Lado(pts[0][0], pts[0][1], pts[-1][0], pts[-1][1], a)
    return saida


def lado_entre(p, q, as_cm2: float) -> tuple[tuple[float, float], Lado]:
    """(chave, `Lado`) do tirante entre dois pontos, com a chave de `lados_tirantes` (ângulo e distância da reta à origem)."""
    ang = math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])) % 180.0
    ang = 0.0 if ang > 180.0 - 1e-6 else ang
    ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    a, b = sorted((p, q), key=lambda t: t[0] * ux + t[1] * uy)
    return (round(ang, 3), round(-uy * p[0] + ux * p[1], 4)), Lado(a[0], a[1], b[0], b[1], as_cm2)


def secoes_uniformes(trelica) -> tuple[float, float]:
    """(As,x; As,y) em cm² da malha uniforme do fundo (D-437, hipótese): em cada direção, a maior soma das componentes
    das áreas dos tirantes inferiores tracionados (As = T/fyd, B3) que atravessam um corte perpendicular a ela, os
    cortes no meio entre as coordenadas distintas dos nós (equilíbrio da seção da treliça de Blévot; Fusco, Técnica de
    armar as estruturas de concreto, 1995, cap. 13: a armadura do tirante pode ser distribuída na largura do bloco)."""
    return _secoes(trelica, "tirante")


def _secoes(trelica, tipo: str) -> tuple[float, float]:
    """A maior soma por corte de `secoes_uniformes`, para as barras de aço do `tipo` da treliça."""
    nos = trelica.modelo.nos
    tir = []
    for b in trelica.barras:
        if b.barra.tipo != tipo or b.forca <= 0 or 1e4 * b.as_nec < MIN_AS:
            continue
        (xi, yi, _), (xj, yj, _) = nos[b.barra.i].xyz, nos[b.barra.j].xyz
        comp = math.hypot(xj - xi, yj - yi)
        if comp < 1e-9:
            continue
        tir.append(((xi, yi), (xj, yj), 1e4 * b.as_nec, abs(xj - xi) / comp, abs(yj - yi) / comp))
    res = []
    for k in (0, 1):
        coords = sorted({round(p[k], 6) for a, b_, *_ in tir for p in (a, b_)})
        melhor = 0.0
        for c0, c1 in zip(coords, coords[1:]):
            corte = (c0 + c1) / 2.0
            soma = sum(a_s * (cx if k == 0 else cy) for a, b_, a_s, cx, cy in tir
                       if min(a[k], b_[k]) < corte < max(a[k], b_[k]))
            melhor = max(melhor, soma)
        res.append(melhor)
    return res[0], res[1]


def tirantes_superiores(trelica, bloco: Bloco) -> tuple[TiranteSuperior, ...]:
    """Q.9c1 (D-668): os tirantes superiores tracionados da treliça por direção das barras: a maior soma por corte
    (`_secoes`, As = T/fyd) e a faixa, a menor largura perpendicular das seções em que eles chegam (pilar: extensão do
    contorno; estaca: diâmetro) mais d, no máximo o lado do bloco (D-668)."""
    nos = trelica.modelo.nos
    usadas = [b for b in trelica.barras if b.barra.tipo == "superior" and b.forca > 0 and 1e4 * b.as_nec >= MIN_AS]
    if not usadas:
        return ()
    pilares = {p.id: p for p in bloco.pilares}
    estacas = {e.id: e for e in bloco.estacas}
    def largura(dono, k):                       # k = 1: perpendicular a x (extensão em y); k = 0: em x
        if dono in pilares:
            pts = pilares[dono].contorno()
            return max(p[k] for p in pts) - min(p[k] for p in pts)
        return estacas[dono].diametro
    ax, ay = _secoes(trelica, "superior")
    saida = []
    for d, a_s, k, comp in (("x", ax, 1, 0), ("y", ay, 0, 1)):
        if a_s < MIN_AS:
            continue
        donos = {nos[i].dono for b in usadas for i in (b.barra.i, b.barra.j)
                 if abs(nos[b.barra.j].xyz[comp] - nos[b.barra.i].xyz[comp]) > 1e-9}
        # D-668 item 1 (Eng. Rodrigo, 27/11/2026): faixa = seção + d (d/2 de cada lado, abertura da biela sob o pilar
        # até a altura útil, Schlaich, Schäfer e Jennewein, 1987), no máximo a dimensão do bloco
        d_util = bloco.altura - trelica.modelo.d_linha
        lado = max(p[k] for p in bloco.contorno) - min(p[k] for p in bloco.contorno)
        saida.append(TiranteSuperior(d, a_s, min(lado, min(largura(o, k) for o in donos) + d_util)))
    return tuple(saida)


def em_grade(bloco: Bloco) -> bool:
    """Estacas numa grade retangular completa (cada x com cada y): os blocos do escritório em grade levam faixas
    sobre as estacas (B10 3-3, B6 6×4); fora de grade (2-1-2, 3-2-3, 4-3-4), malha uniforme (D-437)."""
    xs = {round(e.x, 4) for e in bloco.estacas}
    ys = {round(e.y, 4) for e in bloco.estacas}
    pts = {(round(e.x, 4), round(e.y, 4)) for e in bloco.estacas}
    return len(pts) == len(xs) * len(ys)


def _do_arranque_diagonal(nos, b) -> bool:
    """D-2072: tirante com uma ponta na base de um arranque (Q.5d3), em qualquer direção: a base fica sob o pilar, onde
    não há estaca nem faixa (a linha dele daria uma faixa de largura nula)."""
    return "arranque" in (nos[b.barra.i].tipo, nos[b.barra.j].tipo)


def tirantes_dos_arranques(trelica) -> tuple[float, float]:
    """D-2072 (OBRA-7, 11/12/2026): (As em x, As em y), cm², da malha inferior que leva os tirantes da base dos arranques
    tracionados (Q.5d3) até as estacas e entre si (Q.9c4). A base do arranque fica sob o pilar, no meio da malha inferior; cada
    tirante T de direção (dx, dy) é decomposto nas direções das barras, T·|dx|/L em x e T·|dy|/L em y (HIPÓTESE
    CONSERVADORA: |cos α| + |sen α| ≥ 1). Num corte perpendicular a x passam, do mesmo lado, os tirantes que vão para
    +x ou os que vão para −x: As em x = o maior das duas somas (idem em y). Vai à malha de distribuição da direção, que
    cobre o bloco todo (antes o detalhe recusava «tirante fora das direções x e y», D-249)."""
    nos = trelica.modelo.nos
    lados = {"+x": 0.0, "-x": 0.0, "+y": 0.0, "-y": 0.0}
    for b in trelica.barras:
        if b.barra.tipo != "tirante" or b.forca <= 0 or 1e4 * b.as_nec < MIN_AS or not _do_arranque_diagonal(nos, b):
            continue
        a, c = nos[b.barra.i], nos[b.barra.j]
        if a.tipo != "arranque":
            a, c = c, a
        dx, dy = c.xyz[0] - a.xyz[0], c.xyz[1] - a.xyz[1]
        L = math.hypot(dx, dy)
        if L < 1e-9:
            continue
        area = 1e4 * b.as_nec
        lados["+x" if dx > 0 else "-x"] += area * abs(dx) / L
        lados["+y" if dy > 0 else "-y"] += area * abs(dy) / L
    return max(lados["+x"], lados["-x"]), max(lados["+y"], lados["-y"])


def linhas_tirantes(trelica) -> dict[tuple[str, float], float]:
    """Tirantes inferiores tracionados de uma solução da treliça (B3, As = T/fyd), agrupados por linha: ("x", y) para
    os paralelos a x, ("y", x) para os paralelos a y, ("diagonal", 0) para os demais; vale a maior área (cm²) da
    linha."""
    nos = trelica.modelo.nos
    linhas: dict[tuple[str, float], float] = {}
    for b in trelica.barras:
        if b.barra.tipo != "tirante" or b.forca <= 0 or 1e4 * b.as_nec < MIN_AS or _do_arranque_diagonal(nos, b):
            continue
        (xi, yi, _), (xj, yj, _) = nos[b.barra.i].xyz, nos[b.barra.j].xyz
        if abs(yi - yj) < 1e-6:
            chave = ("x", round(yi, 6))
        elif abs(xi - xj) < 1e-6:
            chave = ("y", round(xi, 6))
        else:
            chave = ("diagonal", 0.0)
        linhas[chave] = max(linhas.get(chave, 0.0), 1e4 * b.as_nec)
    return linhas


def _area(phi: float) -> float:
    return math.pi * (phi / 10.0) ** 2 / 4.0        # cm²


def _pino(phi: float, aco: str) -> float:
    """cm: pino de dobramento das barras longitudinais, NBR 6118:2023 Tabela 9.1 (CA-50: 5ø se ø < 20, 8ø se ø ≥ 20)."""
    d = br.pino_minimo(phi, aco, "longitudinal")
    if d is None:
        raise ForaDoDominio(f"sem pino de dobramento para ø{phi:g} {aco} (Tabela 9.1)")
    return d / 10.0


def _baixo(v: float) -> int:
    """cm para baixo (folgas_3d, D-384): a peça não passa da posição calculada."""
    return int(math.floor(v + 1e-6))


def _cm(v: float) -> int:
    return int(math.ceil(v - 1e-6))


def _mais_proximo(v: float) -> int:
    """Arredondamento ao cm mais próximo, meio para cima (o modelo dá 77,1 → 77; `round` do Python iria ao par)."""
    return int(math.floor(v + 0.5 + 1e-9))


def _n_barras(trecho: float, s: int, real: bool = False) -> int:
    """Modelo do escritório: ⌊trecho/s⌋ + 1. `real` (folgas_3d, D-384): ⌈largura/s⌉ + 1, espaçamento real ≤ s."""
    if real:
        return int(math.ceil(trecho / s - 1e-9)) + 1
    return int(math.floor(trecho / s + 1e-9)) + 1


def espacamento_limite(phi: float, par: Parametros) -> int:
    """D-2071: menor espaçamento (cm inteiros, eixo a eixo) da malha quando nada cabe até `s_min`: φ mais a folga livre
    max(`folga_livre_min`, φ) da NBR 6118:2023, 18.3.2.2 (barras horizontais: ≥ 20 mm, ≥ φ e ≥ 1,2·dmax) com os
    2,5 cm do escritório (nota «GARANTIR ESPAÇAMENTO … DE NO MÍNIMO 2.5cm ENTRE AS BARRAS», PADRAO-DESENHO-BLOCOS),
    que cobrem 1,2·dmax até brita de 19 mm (HIPÓTESE, D-2071). ø25: 2,5 + 2,5 = 5 cm."""
    return int(math.ceil(phi / 10.0 + max(par.folga_livre_min, phi / 10.0) - 1e-9))


def _malha(as_nec: float, trecho: float, par: Parametros, phi_min: float, s_max: int,
           real: bool = False) -> tuple[float, int, int]:
    """Menor bitola e maior espaçamento (cm inteiros, de s_max a s_min) com n·A ≥ As. D-2071 (OBRA-7, B2): sem
    nenhuma bitola que caiba até s_min, desce o espaçamento abaixo de s_min (o maior que serve, com a menor bitola
    nele) até o limite `espacamento_limite` de cada bitola (folga livre do escritório e da 18.3.2.2), como o TQS
    (B2 da OBRA-7: ø25 c/7,5)."""
    bitolas = [b for b in par.bitolas if b >= phi_min - 1e-9]
    for phi in bitolas:
        for s in range(s_max, par.s_min - 1, -1):
            n = _n_barras(trecho, s, real)
            if n * _area(phi) >= as_nec - 1e-9:
                return phi, s, n
    for s in range(min(s_max, par.s_min - 1), 0, -1):       # o maior espaçamento primeiro (exequível), depois a
        for phi in (b for b in bitolas if s >= espacamento_limite(b, par)):          # menor bitola que cabe nele
            n = _n_barras(trecho, s, real)
            if n * _area(phi) >= as_nec - 1e-9:
                return phi, s, n
    raise ForaDoDominio(f"malha de {as_nec:.2f} cm² não cabe em {trecho:.0f} cm com as bitolas e o espaçamento "
                        "mínimo dos critérios")


def recuo_segunda_camada(phi: float, livre_min: float = None) -> float:
    """cm, de cada lado: quanto o U da 2ª camada da faixa (Q.9f5) fica por dentro do da 1ª, eixo a eixo: φ + ah, com
    ah = máx(2 cm; φ; 1,2·dmáx) (NBR 6118:2023 18.3.2.2), o reto ao cm inteiro para cima."""
    ah = max(LIVRE_MIN_MODELO_14_11 if livre_min is None else livre_min, phi / 10.0, 1.2 * DMAX_AGREGADO)
    return math.ceil(2.0 * (phi / 10.0 + ah) - 1e-9) / 2.0


def _faixa(as_nec: float, largura: float, phi_min: float, par: Parametros,
           malha: tuple[float, int] | None = None) -> tuple[float, int, int]:
    """Menor bitola (a partir da bitola da malha) cujas n = ⌈As/A⌉ barras cabem numa camada na faixa: n·φ +
    (n − 1)·ah ≤ largura, com ah = máx(2 cm; φ; 1,2·dmáx) e dmáx = 19 mm (brita 1, hipótese), NBR 6118:2023, 18.3.2.2.
    `malha` = (φ, s_real) da malha da mesma camada, s_real o espaçamento real entre eixos (folgas_3d, D-384 item 5): as
    barras da faixa vão nos vãos da malha, então cabem junto com as m = ⌊largura/s_real⌋ + 1 barras da malha que podem
    cair na faixa (o máximo num trecho fechado): (n + m)·φmáx + (n + m − 1)·ah ≤ largura, com φmáx a maior das duas
    bitolas.
    Q.9f5 (pranchas 006/007 do escritório): se nenhuma bitola cabe numa camada, a menor bitola cujas ⌈n/2⌉ barras
    cabem em cada uma de duas camadas, pela mesma regra. Devolve (φ, n, camadas)."""
    for camadas in (1, 2):
        for phi in (b for b in par.bitolas if b >= phi_min - 1e-9):
            n = max(int(math.ceil(as_nec / _area(phi) - 1e-9)), 1)
            k = int(math.ceil(n / camadas))             # barras na camada mais cheia
            m, phi_max = 0, phi
            if malha is not None:
                m, phi_max = int(math.floor(largura / malha[1] + 1e-9)) + 1, max(phi, malha[0])
            ah = max(LIVRE_MIN_MODELO_14_11, phi_max / 10.0, 1.2 * DMAX_AGREGADO)
            cabe = (k + m) * phi_max / 10.0 + (k + m - 1) * ah <= largura + 1e-9
            if cabe:
                return phi, n, camadas
    raise ForaDoDominio(f"faixa de {largura:.0f} cm não comporta {as_nec:.2f} cm² em duas camadas com as bitolas "
                        "dos critérios")


def _retangulo(bloco: Bloco) -> tuple[float, float, float, float]:
    xs = sorted({round(x, 9) for x, _ in bloco.contorno})
    ys = sorted({round(y, 9) for _, y in bloco.contorno})
    if len(bloco.contorno) != 4 or len(xs) != 2 or len(ys) != 2:
        raise ForaDoDominio("detalhe automático só para bloco retangular de lados paralelos a x e y (D-249)")
    return xs[0], xs[1], ys[0], ys[1]


def armar(bloco: Bloco, nec: Necessidades, par: Parametros = Parametros()) -> ArmacaoBloco:
    x0, x1, y0, y1 = _retangulo(bloco)
    lx, ly, h = 100 * (x1 - x0), 100 * (y1 - y0), 100 * bloco.altura
    c, emb = 100 * bloco.cobrimento, 100 * bloco.embutimento
    reto_x, reto_y = lx - 2 * c, ly - 2 * c
    avisos: list[str] = []
    pecas: list[Peca] = []

    folga = par.folgas_3d

    # pele (faces laterais): pares de U, reto em x e pernas em y
    altura_pele = h - emb - c
    phi_p, s_p, camadas = _malha(nec.as_face * altura_pele / 100.0, altura_pele, par, par.bitola_min_pele,
                                 par.s_max_pele)
    l0 = par.traspasse_pele * phi_p / 10.0
    mais = 0.0 if folga else par.folga_pele                       # D-384 (1): pele com o cobrimento até ela
    perna_p = _mais_proximo((reto_y + mais + l0) / 2.0)
    pecas.append(Peca("pele", phi_p, camadas, s_p, (perna_p, _cm(reto_x + mais), perna_p), grupos=2,
                      as_req=nec.as_face * altura_pele / 100.0))
    # D-384 (1): as malhas entram ø_pele; c_ef é a distância da face à borda de fora das malhas
    c_ef = c + phi_p / 10.0 if folga else c
    malha_x, malha_y = lx - 2 * c_ef, ly - 2 * c_ef

    def _dentro(lado: float, phi_fora: float) -> float:
        """D-384 (2): largura da distribuição da camada de dentro, depois da dobra da de fora."""
        return lado - 2 * (c_ef + phi_fora / 10.0 + _pino(phi_fora, par.aco) / 2.0)

    # malha inferior: de fora a paralela a x, de dentro a paralela a y (D-384); faixas sobre as estacas
    # (22.7.4.1.1): a faixa leva a área inteira do tirante. A malha de distribuição (22.7.4.1.2) não é abatida
    # (leitura conservadora; o texto admite "adicional" ou "completando", D-249).
    for f in nec.faixas:
        if f.direcao not in ("x", "y"):
            raise ForaDoDominio("tirante fora das direções x e y: detalhe automático não disponível (D-249)")
    perna_inf = _mais_proximo(h / 2.0 - c)
    inf: dict[str, tuple[float, int, int]] = {}
    faixas: list[tuple[Faixa, float, int]] = []
    phi_dir: dict[str, float] = {}        # D-384 (4): maior bitola da direção (malha e faixas), para as folgas
    for d, largura, as_d in (("x", malha_y, nec.as_dist_x), ("y", malha_x, nec.as_dist_y)):
        if folga and d == "y":
            largura = _dentro(lx, phi_dir["x"])
            # Q.9f5: a dobra do U de dentro da faixa x em duas camadas também fica fora da malha y
            largura -= 2 * max([recuo_segunda_camada(phi) for f, phi, _n, k in faixas if f.direcao == "x" and k == 2],
                               default=0.0)
        inf[d] = _malha(as_d, largura, par, par.bitola_min_inferior, par.s_max_inferior, folga)
        for f in (f for f in nec.faixas if f.direcao == d):
            em_x = d == "x"
            sob = [e.largura((0.0, 1.0) if em_x else (1.0, 0.0)) for e in bloco.estacas   # φ, ou a largura da seção
                   if abs((e.y if em_x else e.x) - f.posicao) < 1e-6]                # transversal à faixa (Q.5d2)
            larg = FAIXA_SOBRE_DIAMETRO * 100 * min(sob, default=0.0)
            if folga:   # Q.9f5: a faixa só vai até a borda da malha da camada (depois das dobras de fora, D-384)
                borda = c_ef if em_x else (lx - largura) / 2.0
                lo_b, hi_b = (100 * y0, 100 * y1) if em_x else (100 * x0, 100 * x1)
                meio = 100 * f.posicao
                larg = max(0.0, min(meio + larg / 2.0, hi_b - borda) - max(meio - larg / 2.0, lo_b + borda))
            phi_m, _s, n_m = inf[d]       # espaçamento real entre eixos da malha (contagem pela largura real)
            s_real = (largura - phi_m / 10.0) / (n_m - 1) if n_m > 1 else largura
            faixas.append((f, *_faixa(f.as_cm2, larg, inf[d][0], par, (phi_m, s_real) if folga else None)))
        phi_dir[d] = max([inf[d][0]] + [phi for f, phi, _n, _k in faixas if f.direcao == d])

    # malha superior: As das faces por metro na largura (lado − 2c); de fora a paralela a y, de dentro a paralela a x
    sup, as_sup = {}, {}
    for d, largura, largura_n in (("y", reto_x, malha_x), ("x", reto_y, malha_y)):
        phi_min = par.bitola_min_superior
        as_sup[d] = max(nec.as_face * largura / 100.0, as_superior_total(nec, d, largura))
        while True:
            if folga:   # D-384 (3b): depois da dobra da inferior da outra direção; (2) na de dentro, o mais estreito
                outra = "x" if d == "y" else "y"
                phi_o = phi_dir[outra]
                borda = c_ef + phi_o / 10.0 + _pino(phi_o, par.aco) / 2.0
                if d == "x":    # D-384 (1b): folga ah entre as pernas da superior x e as da inferior y no canto
                    borda += max(LIVRE_MIN_MODELO_14_11, phi_o / 10.0, phi_min / 10.0, 1.2 * DMAX_AGREGADO)
                largura_n = (lx if d == "y" else ly) - 2 * borda
                if d == "x":    # D-384 (2b): depois da dobra da superior y, que está recuada pela regra 3
                    py = sup["y"][0]
                    reto_y_cm = _baixo(malha_y - 2 * (phi_dir["y"] / 10.0 + _pino(phi_dir["y"], par.aco) / 2.0
                                                      + py / 10.0))
                    borda_2 = (ly - reto_y_cm) / 2.0 + py / 10.0 + _pino(py, par.aco) / 2.0
                    largura_n = min(largura_n, ly - 2 * borda_2)
            sup[d] = _malha(as_sup[d], largura_n, par, phi_min, par.s_max_superior, folga)
            if sup[d][0] <= phi_min + 1e-9 or not folga:
                break
            phi_min = sup[d][0]          # a bitola subiu: refaz a folga ah com ela
    if folga:                                                      # D-384 (3)
        # a 2ª camada inferior assenta sobre a 1ª inteira: faixa em duas camadas ocupa 2φ + av (Q.9f5)
        esp = {d: max([phi_dir[d] / 10.0] + [2 * phi / 10.0 + max(LIVRE_MIN_MODELO_14_11, phi / 10.0, 0.5 * DMAX_AGREGADO)
                                             for f, phi, _n, k in faixas if f.direcao == d and k == 2])
               for d in ("x", "y")}
        perna_ext = _baixo(h - c - emb - esp["x"] - esp["y"])
        recuo = {d: phi_dir[d] / 10.0 + _pino(phi_dir[d], par.aco) / 2.0 + sup[d][0] / 10.0 for d in ("x", "y")}
        for d in ("x", "y"):    # Q.9f5: e por dentro da dobra do U de dentro da faixa em duas camadas da direção
            recuo[d] += max([recuo_segunda_camada(phi) for f, phi, _n, k in faixas if f.direcao == d and k == 2],
                            default=0.0)
        reto_sup = {"x": malha_x - 2 * recuo["x"], "y": malha_y - 2 * recuo["y"]}
    else:
        perna_ext = _cm(h - c - (emb + par.pe_superior))
        reto_sup = {"x": reto_x, "y": reto_y}
    reto_cm = _baixo if folga else _cm              # D-384: retos para baixo (como a D-382), para não invadir a pele
    perna_int = perna_ext - _cm(sup["y"][0] / 10.0)
    pecas.append(Peca("superior x", sup["x"][0], sup["x"][2], sup["x"][1],
                      (perna_int, reto_cm(reto_sup["x"]), perna_int), as_req=as_sup["x"]))
    for d, reto in (("x", malha_x), ("y", malha_y)):
        phi, s, n = inf[d]
        pecas.append(Peca(f"inferior {d}", phi, n, s, (perna_inf, reto_cm(reto), perna_inf),
                          as_req=nec.as_dist_x if d == "x" else nec.as_dist_y))
    pecas.append(Peca("superior y", sup["y"][0], sup["y"][2], sup["y"][1],
                      (perna_ext, reto_cm(reto_sup["y"]), perna_ext), as_req=as_sup["y"]))
    if folga:
        avisos.append("detalhe com as folgas do 3D (D-384, aguarda o Eng. Rodrigo): comprimentos diferentes do modelo "
                      "do escritório")
    for f, phi, n, k in sorted(faixas, key=lambda t: nec.faixas.index(t[0])):
        reto = malha_x if f.direcao == "x" else malha_y
        if k == 1:
            pecas.append(Peca(f"faixa {f.direcao}", phi, n, None, (perna_inf, reto_cm(reto), perna_inf),
                              posicao=f.posicao, as_req=f.as_cm2))
            continue
        # Q.9f5 (pranchas 006/007, uma marca por camada, D-253 d): ⌈n/2⌉ barras na camada de baixo, com as peças da
        # malha; o resto na de cima, a φ + av acima, num U por dentro do de baixo: reto 2·(φ + ah) mais curto (pernas a
        # ah livres das de baixo) e perna φ + av mais curta (as pontas na mesma altura), NBR 6118:2023 18.3.2.2
        n1 = (n + 1) // 2
        av = max(LIVRE_MIN_MODELO_14_11, phi / 10.0, 0.5 * DMAX_AGREGADO)
        pecas.append(Peca(f"faixa {f.direcao}", phi, n1, None, (perna_inf, reto_cm(reto), perna_inf),
                          posicao=f.posicao, camadas=2, camada=1, as_req=f.as_cm2 * n1 / n))
        perna_2 = perna_inf - int(math.ceil(phi / 10.0 + av - 1e-9))
        pecas.append(Peca(f"faixa {f.direcao}", phi, n - n1, None,
                          (perna_2, reto_cm(reto) - int(round(2 * recuo_segunda_camada(phi))), perna_2),
                          posicao=f.posicao, camadas=2, camada=2, as_req=f.as_cm2 * (n - n1) / n))

    if nec.arranque is not None:
        a = nec.arranque
        pecas.append(Peca("arranque", a.bitola, a.quantidade, None, (a.comprimento_cm,)))
    if nec.estribos is not None:
        e = nec.estribos
        pecas.append(Peca("estribo", e.bitola, e.quantidade, e.espacamento_cm, (e.comprimento_cm,)))
    return ArmacaoBloco(bloco.id, tuple(_numerar(pecas)), tuple(nec.avisos) + tuple(avisos), folga)


def _numerar(pecas: list[Peca]) -> list[Peca]:
    """Marcas na ordem das famílias do modelo; peças iguais (bitola e trechos) ficam com a mesma marca."""
    marcas: dict[tuple, int] = {}
    saida = []
    for p in pecas:
        chave = (p.bitola, p.trechos, tuple(p.variaveis))
        if chave not in marcas:
            marcas[chave] = len(marcas) + 1
        saida.append(replace(p, marca=marcas[chave]))
    return saida


# --- bloco de 2 estacas: arranjo das pranchas 006/007 do escritório (D-429) ------------------------------------------
ESTACAS_EM_LINHA = 2
ESTACAS_EM_LINHA_MAX = 3          # 3 em linha: SB1 do escritório (22/11/2026), no arranjo do BE25
S_PELE_DUAS, S_ESTRIBO_DUAS, S_SUPERIOR_DUAS = 15, 20, 20     # cm: C/15, C/20 e C/20 do BE25 e do BE29 (prancha 007)
FOLGA_TIRANTE = 2.5     # cm entre a ponta da perna do tirante e a face de cima menos o cobrimento (BE25 e BE29)


def _meio_para_cima(v: float) -> int:
    return int(math.floor(v + 0.5 + 1e-9))


def perna_tirante_duas(bloco: Bloco, phi_t: float) -> int:
    """cm: perna do U do tirante do bloco de 2 estacas (D-429, BE25 e BE29): h − emb − c − 2,5 cm − ø."""
    h, c, emb = 100 * bloco.altura, 100 * bloco.cobrimento, 100 * bloco.embutimento
    return _meio_para_cima(h - emb - c - FOLGA_TIRANTE - phi_t / 10.0)


def trechos_superior_duas(bloco: Bloco, phi_p: float, phi_s: float, aco: str) -> tuple[int, int]:
    """(reto, perna) em cm do U superior do bloco de 2 estacas (D-429): reto ⌈lx − 2c − 2ø_pele − ø⌉ e perna pelo
    gancho a 90° (8ø + D/2 + ø, NBR 6118:2023 9.4.2.3)."""
    from estructo.aplicacoes.sapata import perna_minima_gancho
    x0, x1, _y0, _y1 = _retangulo(bloco)
    lx, c = 100 * (x1 - x0), 100 * bloco.cobrimento
    reto = int(math.ceil(lx - 2 * c - 2 * phi_p / 10.0 - phi_s / 10.0 - 1e-6))
    return reto, _meio_para_cima(perna_minima_gancho(phi_s, aco))


def impor_longitudinal_duas(bloco: Bloco, arm: ArmacaoBloco, impostas: dict,
                            par: Parametros = Parametros()) -> ArmacaoBloco:
    """Painel «Armadura longitudinal» do editor de blocos (TQS V26, EAGUBLOCARM; Eng. Rodrigo, 28/11/2026): o corte
    A-A com a bitola e a quantidade (e, na superior, o espaçamento) escolhidas pelo engenheiro no lugar das do
    dimensionamento. `impostas` = {"inferior": {"bitola", "quantidade"}, "superior": {"bitola", "quantidade",
    "espacamento"}}; as pernas e os retos se refazem pela bitola nova (`perna_tirante_duas`,
    `trechos_superior_duas`) e as marcas se renumeram, como o TQS regera o desenho. Só no arranjo de 2 estacas
    (D-429); nos outros a armação volta como está."""
    if not impostas or not any(p.familia == "estribo transversal" for p in arm.pecas):
        return arm
    phi_p = next((p.bitola for p in arm.pecas if p.familia == "anel pele"), 0.0)
    novas = []
    for p in arm.pecas:
        if p.familia == "faixa x" and impostas.get("inferior"):
            e = impostas["inferior"]
            phi = float(e.get("bitola", p.bitola))
            perna = perna_tirante_duas(bloco, phi)
            p = replace(p, bitola=phi, quantidade=max(int(e.get("quantidade", p.quantidade)), 2),
                        trechos=(perna, p.trechos[1], perna))
        elif p.familia == "superior x" and impostas.get("superior"):
            e = impostas["superior"]
            phi = float(e.get("bitola", p.bitola))
            reto, perna = trechos_superior_duas(bloco, phi_p, phi, par.aco)
            p = replace(p, bitola=phi, quantidade=max(int(e.get("quantidade", p.quantidade)), 2),
                        espacamento_cm=int(e.get("espacamento", p.espacamento_cm) or p.espacamento_cm),
                        trechos=(perna, reto, perna))
        novas.append(replace(p, marca=0))
    return replace(arm, pecas=tuple(_numerar(novas)))


def em_linha_x(bloco: Bloco) -> bool:
    """Bloco de 2 estacas, ou de 3 em linha (SB1 do escritório, mesmo estilo do BE25), com a linha das estacas ao
    longo de x (o lançamento gira o bloco para isso)."""
    return ESTACAS_EM_LINHA <= len(bloco.estacas) <= ESTACAS_EM_LINHA_MAX \
        and all(abs(e.y - bloco.estacas[0].y) < 1e-6 for e in bloco.estacas)


def armar_duas_estacas(bloco: Bloco, nec: Necessidades, par: Parametros = Parametros()) -> ArmacaoBloco:
    """D-429 (Eng. Rodrigo, 21/11/2026: «Prancha 007 (BE25)»): bloco de 2 estacas armado como o BE25 e o BE29 da
    prancha 007 do escritório. Peças, na ordem das marcas:
    - N1 pele: anéis horizontais fechados (a × b) = (lx − 2c) × (ly − 2c), C/15 na altura h − emb − c;
    - N2 tirante sobre as estacas: U de ⌈As/A⌉ barras (a área inteira do tirante da treliça, 22.7.4.1.1, e nunca
      menos que 2, uma em cada canto do estribo), reto ⌈lx − 2c − 2ø_pele⌉, pernas h − emb − c − ø − 2,5 cm;
    - N3 superior: U de barras C/20 com a armadura das faces (22.7.4.1.2), reto ⌈lx − 2c − 2ø_pele − ø⌉, pernas pelo
      gancho a 90° (8ø + D/2 + ø, NBR 6118:2023 9.4.2.3);
    - N4 estribos verticais fechados C/20 ao longo do bloco, b = ly − 2c − 2ø_pele − 2ø (ao cm, meio para cima) e
      h = h_bloco − emb − 2c, com a armadura das faces.
    Os comprimentos dos fechados levam os dois ganchos a 135° (`aplicacoes.sapata.gancho_estribo_cm`: ponta 5ø ≥ 5 cm
    e o arco no pino da Tabela 9.2). Medidas conferidas com o BE25 e o BE29 no teste; onde a prancha não segue uma regra
    só (estribo ø10 do BE29, 261 contra 257), fica a regra da norma (D-429)."""
    from estructo.aplicacoes.sapata import gancho_estribo_cm
    if not em_linha_x(bloco):
        raise ForaDoDominio("arranjo de 2 estacas (D-429) só com as estacas em linha ao longo de x")
    for f in nec.faixas:
        if f.direcao != "x":
            raise ForaDoDominio("bloco de 2 estacas com tirante fora da linha das estacas: detalhe automático não "
                                "disponível (D-429)")
    x0, x1, y0, y1 = _retangulo(bloco)
    lx, ly, h = 100 * (x1 - x0), 100 * (y1 - y0), 100 * bloco.altura
    c, emb = 100 * bloco.cobrimento, 100 * bloco.embutimento
    a_pele, b_pele = _mais_proximo(lx - 2 * c), _mais_proximo(ly - 2 * c)
    altura_pele = h - emb - c
    phi_p, s_p, n_p = _malha(nec.as_face * altura_pele / 100.0, altura_pele, par, par.bitola_min_pele, S_PELE_DUAS)

    def fechado(a: float, b: float, phi: float) -> int:
        g = gancho_estribo_cm(phi, par.aco)
        if g is None:
            raise ForaDoDominio(f"sem pino de dobramento para o estribo ø{phi:g} (Tabela 9.2)")
        return _meio_para_cima(2 * (a + b) + 2 * g)

    # estribos verticais: armadura das faces (cm²/m) em cada ramo, ao longo de lx − 2c
    # Q.9c1 (D-668): o ramo de cima dos estribos (barras em y) leva também o tirante superior em y
    as_e = max(nec.as_face * (lx - 2 * c) / 100.0, as_superior_total(nec, "y", lx - 2 * c))
    phi_e, s_e, n_e = _malha(as_e, lx - 2 * c, par, par.bitola_min_superior, S_ESTRIBO_DUAS)
    b_e = _meio_para_cima(ly - 2 * c - 2 * phi_p / 10.0 - 2 * phi_e / 10.0)
    h_e = _meio_para_cima(h - emb - 2 * c)
    # tirante: a maior área da linha das estacas, na largura livre dentro do estribo
    as_t = max([f.as_cm2 for f in nec.faixas] + [nec.as_dist_x, 0.0])
    phi_t, n_t, camadas = _faixa(max(as_t, MIN_AS), b_e - 2 * phi_e / 10.0, par.bitola_min_inferior, par)
    if camadas != 1:
        raise ForaDoDominio("tirante do bloco de 2 estacas em duas camadas: detalhe automático não disponível (D-429)")
    n_t = max(n_t, 2)
    reto_t = int(math.ceil(lx - 2 * c - 2 * phi_p / 10.0 - 1e-6))
    perna_t = perna_tirante_duas(bloco, phi_t)
    # superior: armadura das faces na largura do estribo
    largura_s = ly - 2 * c
    as_s = max(nec.as_face * largura_s / 100.0, as_superior_total(nec, "x", largura_s))
    phi_s, s_s, n_s = _malha(as_s, largura_s, par, par.bitola_min_superior, S_SUPERIOR_DUAS)
    reto_s, perna_s = trechos_superior_duas(bloco, phi_p, phi_s, par.aco)
    pecas = [
        Peca("anel pele", phi_p, n_p, s_p, (a_pele, b_pele), comprimento=fechado(a_pele, b_pele, phi_p),
             as_req=nec.as_face * altura_pele / 100.0),
        Peca("faixa x", phi_t, n_t, None, (perna_t, reto_t, perna_t), posicao=bloco.estacas[0].y, as_req=as_t),
        Peca("superior x", phi_s, n_s, s_s, (perna_s, reto_s, perna_s), as_req=as_s),
        Peca("estribo transversal", phi_e, n_e, s_e, (b_e, h_e), comprimento=fechado(b_e, h_e, phi_e),
             as_req=as_e),
    ]
    if nec.arranque is not None:
        a = nec.arranque
        pecas.append(Peca("arranque", a.bitola, a.quantidade, None, (a.comprimento_cm,)))
    if nec.estribos is not None:
        e = nec.estribos
        pecas.append(Peca("estribo", e.bitola, e.quantidade, e.espacamento_cm, (e.comprimento_cm,)))
    return ArmacaoBloco(bloco.id, tuple(_numerar(pecas)), tuple(nec.avisos), False)


# --- blocos maiores (4 ou mais estacas): arranjo do B10 da prancha 006 do escritório (D-433) ---------------------------
ESTACAS_BLOCO_MAIOR_B10 = 4


def barras_da_gaiola_na_faixa(largura: float, phi_t: float, phi_g: float, s_g: float) -> int:
    """Quantas barras da gaiola (espaçamento s_g, cm) podem cair na faixa do tirante de largura `largura` (cm) ou a
    menos de a_h + ø das pontas dela (essas entram na faixa, `GeometriaB10`): ⌊(largura + 2·(a_h + ø))/s⌋ + 1."""
    phi_max = max(phi_t, phi_g) / 10.0
    ah = max(LIVRE_MIN, phi_max, 1.2 * DMAX_AGREGADO)
    return int(math.floor((largura + 2 * (ah + phi_max)) / s_g + 1e-9)) + 1


def largura_faixa_desenho(phi_estaca: float, k: int, phi_t: float, phi_g: float, s_g: float) -> float:
    """cm, largura da faixa do tirante no desenho (D-480): 0,8·φ da estaca (as barras dentro do diâmetro, um pouco
    para dentro) se as k barras do tirante e as m da gaiola que caem nela (`barras_da_gaiola_na_faixa`) cabem com o
    livre a_h (NBR 6118:2023 18.3.2.2): (k + m)·ømáx + (k + m − 1)·a_h ≤ largura; senão (muitas barras), 1,2·φ
    (22.7.4.1.1), a largura em que a bitola foi escolhida (`_faixa_com_gaiola`)."""
    dentro = FAIXA_DENTRO_DIAMETRO * phi_estaca
    m = barras_da_gaiola_na_faixa(dentro, phi_t, phi_g, s_g)
    phi_max = max(phi_t, phi_g) / 10.0
    ah = max(LIVRE_MIN, phi_max, 1.2 * DMAX_AGREGADO)
    if (k + m) * phi_max + (k + m - 1) * ah <= dentro + 1e-9:
        return dentro
    return FAIXA_SOBRE_DIAMETRO * phi_estaca


def _faixa_com_gaiola(as_nec: float, largura: float, phi_g: float, s_g: int, par: Parametros,
                      ancora=None) -> tuple:
    """Tirante do arranjo do B10 (D-433 hipótese 6; Eng. Rodrigo, 21/11/2026: «deve ser verificado o espaçamento entre
    os ferros; se estiver pequeno deve ser aumentada a bitola»): as barras da gaiola que caem na faixa ficam entre as
    do tirante, na mesma camada, então a faixa tem de comportar as duas: (k + m)·ømáx + (k + m − 1)·a_h ≤ largura, com
    k as barras do tirante na camada de baixo, m = `barras_da_gaiola_na_faixa` e a_h = máx(2 cm; ømáx; 1,2·dmáx)
    (NBR 6118:2023, 18.3.2.2). A menor bitola, a partir da da gaiola, que cabe numa camada; senão em duas (Q.9f5).
    `ancora(φ, camadas)`: a perna pedida pela ancoragem cabe na altura (critério do TQS «Altura da dobra da armadura
    principal», opção 1: diminui a bitola; D-435).
    D-480 (Eng. Rodrigo, 22/11/2026): pelo menos `par.barras_min_tirante` barras (3). Se a escolha acima dá menos,
    a bitola desce (até `par.bitola_min_tirante`, 8 mm) até ⌈As/A⌉ chegar ao mínimo, a maior bitola que chega e cabe;
    se nem na menor chega, n = mínimo na menor bitola que cabe.
    Devolve (φ, n, camadas)."""
    phi, n, camadas = _faixa_gaiola_sem_minimo(as_nec, largura, phi_g, s_g, par, ancora)
    n_min = par.barras_min_tirante
    if n >= n_min:
        return phi, n, camadas

    def _cabe(phi_, n_, cam_):
        k = int(math.ceil(n_ / cam_))
        m = barras_da_gaiola_na_faixa(largura, phi_, phi_g, s_g)
        phi_max = max(phi_, phi_g) / 10.0
        ah = max(LIVRE_MIN, phi_max, 1.2 * DMAX_AGREGADO)
        return (k + m) * phi_max + (k + m - 1) * ah <= largura + 1e-9 and (ancora is None or ancora(phi_, cam_))
    menores = [b for b in par.bitolas if par.bitola_min_tirante - 1e-9 <= b <= phi + 1e-9]
    for cam in (1, 2):
        for b in sorted(menores, reverse=True):
            n_b = max(int(math.ceil(as_nec / _area(b) - 1e-9)), 1)
            if n_b >= n_min and _cabe(b, n_b, cam):
                return b, n_b, cam
        for b in sorted(menores):
            if _cabe(b, n_min, cam):
                return b, n_min, cam
    return phi, n, camadas          # nada com o mínimo cabe: fica a escolha sem o mínimo


def _faixa_gaiola_sem_minimo(as_nec: float, largura: float, phi_g: float, s_g: int, par: Parametros,
                             ancora=None) -> tuple:
    """A escolha de `_faixa_com_gaiola` sem o mínimo de barras da D-480."""
    for camadas in (1, 2):
        for phi in (b for b in par.bitolas if b >= phi_g - 1e-9):
            n = max(int(math.ceil(as_nec / _area(phi) - 1e-9)), 1)
            k = int(math.ceil(n / camadas))
            m = barras_da_gaiola_na_faixa(largura, phi, phi_g, s_g)
            phi_max = max(phi, phi_g) / 10.0
            ah = max(LIVRE_MIN, phi_max, 1.2 * DMAX_AGREGADO)
            if (k + m) * phi_max + (k + m - 1) * ah <= largura + 1e-9 and (ancora is None or ancora(phi, camadas)):
                return phi, n, camadas
    raise ForaDoDominio(f"faixa de {largura:.0f} cm não comporta {as_nec:.2f} cm² e as barras da gaiola em duas "
                        "camadas com as bitolas dos critérios")


def armar_maior(bloco: Bloco, nec: Necessidades, par: Parametros = Parametros(), uniforme: bool = False) -> ArmacaoBloco:
    """D-433 (Eng. Rodrigo, 21/11/2026: «Sim, igual ao B10»): bloco de 4 ou mais estacas armado como o B10 da prancha
    006. Peças, na ordem das marcas (N1 a N5 do B10):
    - pele: pares de U horizontais, como em `armar` (o N1 do B10, «2x12 N1 C/15»);
    - faixa x: tirante sobre cada linha de estacas em x, n = ⌈As/A⌉ barras na largura 1,2·φ da estaca (22.7.4.1.1),
      U de reto ⌈lx − 2c − 2ø_pele⌉ assentado por cima da malha (as gaiolas x e y do fundo; Eng. Rodrigo,
      21/11/2026: «os tirantes ficam acima da malha»), pernas h − emb − c − ø_gx − ø_gy − 2,5 − ø (a regra do BE25,
      D-429, contada do topo da malha; hipótese conservadora da D-433); faixas iguais têm a mesma marca («2x9 N2»);
    - gaiola x: em cada posição um ∩ de cima e um U de baixo (a mesma peça, `grupos` = 2), barras paralelas a x
      distribuídas em y com As = máx(As de distribuição inferior, As das faces na largura); reto ⌈lx − 2c − 2ø_pele⌉,
      pernas ⌈(H + ℓ0)/2⌉, H = h − emb − c a altura da gaiola, ℓ0 = 40·ø (o traspasse da pele, D-249);
    - faixa y e gaiola y: idem em y, a gaiola y por dentro da x e o tirante y sobre o x; pernas iguais às do x
      (Eng. Rodrigo, 22/11/2026, `_pernas_iguais`).
    Sem malha inferior nem superior separadas (a gaiola faz as duas). Faixa que não cabe numa camada vai em duas, como
    em `armar` (Q.9f5, uma marca por camada).
    `uniforme` (D-437, blocos fora de grade como o B1 de 5, o B2 de 8 e o B13 de 11 estacas do escritório): no lugar
    dos tirantes, uma malha uniforme por direção («malha x», «10 N2 ø10 C/25»), U assentado na gaiola como o tirante,
    com As = máx(As da seção, `secoes_uniformes`; As de distribuição), bitola e espaçamento da malha inferior; a gaiola
    fica construtiva (As das faces, bitola e espaçamento da pele: «2x12 N3 ø6.3 C/20»)."""
    x0, x1, y0, y1 = _retangulo(bloco)
    lx, ly, h = 100 * (x1 - x0), 100 * (y1 - y0), 100 * bloco.altura
    c, emb = 100 * bloco.cobrimento, 100 * bloco.embutimento
    for f in nec.faixas:
        if f.direcao not in ("x", "y") and not uniforme:
            raise ForaDoDominio("tirante fora das direções x e y: detalhe automático não disponível (D-249)")
    quadrado = par.igualar_quadrado and abs(lx - ly) <= par.dif_quadrado_cm + 1e-9
    if quadrado:
        # bloco quadrado em planta: a mesma armadura nas duas direções, a maior delas, para a obra não trocar as
        # direções (Nakajima, Martins e Martins, Manual de boas práticas: montagem das armaduras, 2025, cap. 4)
        dist = max(nec.as_dist_x, nec.as_dist_y)
        uni = max(nec.as_uniforme_x, nec.as_uniforme_y)
        sup = max(nec.as_superior_x, nec.as_superior_y)
        nec = replace(nec, as_dist_x=dist, as_dist_y=dist, as_uniforme_x=uni, as_uniforme_y=uni, as_superior_x=sup,
                      as_superior_y=sup, superiores=tuple(TiranteSuperior(dd, t.as_cm2, t.faixa)
                                                          for t in nec.superiores for dd in ("x", "y")))
    # pele: pares de U como `armar`, mas com a face de fora no cobrimento, sem a folga do modelo Fun_4_4 (o N1 do B10:
    # reto 390 − 2·3 = 384, pernas (240 − 2·3 + 40·1,25)/2 = 142)
    altura_pele = h - emb - c
    phi_p, s_p, camadas_p = _malha(nec.as_face * altura_pele / 100.0, altura_pele, par, par.bitola_min_pele,
                                   par.s_max_pele)
    perna_p = _mais_proximo((ly - 2 * c + par.traspasse_pele * phi_p / 10.0) / 2.0)
    pele = Peca("pele", phi_p, camadas_p, s_p, (perna_p, int(math.floor(lx - 2 * c + 1e-6)), perna_p),
                grupos=2, as_req=nec.as_face * altura_pele / 100.0)   # reto para baixo: a face de fora nunca menos que c
    altura = h - emb - c
    pecas_dir: dict[str, list[Peca]] = {}
    phi_dir: dict[str, float] = {}
    malha = 0.0     # espessura da malha (gaiolas x e y) no fundo: os tirantes vão por cima dela (Eng. Rodrigo, 21/11/2026)
    def _gaiola(d, largura_):
        """(φ, s, n, As pedido) da gaiola: com tirantes ela é a distribuição inferior; com a malha uniforme (D-437), construtiva,
        com a bitola e o espaçamento da pele."""
        sup = as_superior_total(nec, d, largura_)   # Q.7: momento negativo do flexível; Q.9c1: tirante superior
        if uniforme:
            if sup > nec.as_face * largura_ / 100.0:
                return *_malha(sup, largura_, par, par.bitola_min_superior, par.s_max_superior), sup
            as_g = max(nec.as_face * largura_ / 100.0, MIN_AS)
            return *_malha(as_g, largura_, par, par.bitola_min_pele, par.s_max_pele), as_g
        as_g = max(nec.as_dist_x if d == "x" else nec.as_dist_y, nec.as_face * largura_ / 100.0, sup, MIN_AS)
        return *_malha(as_g, largura_, par, par.bitola_min_inferior, par.s_max_inferior), as_g
    for d in ("x", "y"):
        comp_, larg_ = (ly, lx) if d == "x" else (lx, ly)
        larg_g = comp_ - 2 * c - 2 * phi_p / 10.0
        malha += _gaiola(d, larg_g)[0] / 10.0
    for d in ("x", "y"):
        em_x = d == "x"
        comp, larg_total = (lx, ly) if em_x else (ly, lx)
        # retos como o B10: a gaiola arredondada para baixo (N3 381 e N5 231 de 381,5 e 231,5), o tirante para cima
        # (N2 382 e N4 232)
        reto = int(math.ceil(comp - 2 * c - 2 * phi_p / 10.0 - 1e-6))
        reto_g = int(math.floor(comp - 2 * c - 2 * phi_p / 10.0 + 1e-6))
        largura = larg_total - 2 * c - 2 * phi_p / 10.0
        phi_g, s_g, n_g, as_g = _gaiola(d, largura)
        # pernas iguais nas duas direções (Eng. Rodrigo, 22/11/2026: «mantenha o comprimento dos tirantes iguais nas
        # duas direções»): a da gaiola x também na y, que fica por dentro dela; antes a y saía com H − 2·ø_x e 1 cm a
        # menos de perna, e no bloco quadrado as duas gaiolas tinham C diferentes
        perna_g = int(math.ceil((altura + par.traspasse_pele * phi_g / 10.0) / 2.0 - 1e-6))
        tirantes: list[Peca] = []
        linhas = [] if uniforme else [f for f in nec.faixas if f.direcao == d]

        def _larg(f):
            sob = [e.largura((0.0, 1.0) if em_x else (1.0, 0.0)) for e in bloco.estacas
                   if abs((e.y if em_x else e.x) - f.posicao) < 1e-6]
            return FAIXA_SOBRE_DIAMETRO * 100 * min(sob, default=0.0)
        # faixas iguais na direção, como o B10 («2x9 N2», «3x6 N4»): todas pela linha de maior As na menor largura
        # (hipótese conservadora, D-433 item 4)
        def perna_tqs(phi, reto, linhas_, em_x_):
            """Perna «como no TQS» (D-435, hipótese): fator·ℓb (NBR 6118:2023 9.4.2.4, boa aderência, η1 = 2,25,
            fbd = η1·fctd 9.3.2.1) menos o trecho reto além da face de fora da estaca da ponta, até o eixo da perna
            (reto/2 − ø/2 do centro); a maior das linhas da direção (faixas iguais), nunca menos que o gancho de 90°
            (9.4.2.3)."""
            from estructo.aplicacoes.sapata import perna_minima_gancho
            lb = lb_tirante_cm(bloco.fck, phi, par.aco)
            cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
            eixo_perna = reto / 2.0 - phi / 20.0
            pernas = []
            for f in linhas_:
                sob = [e for e in bloco.estacas if abs((e.y if em_x_ else e.x) - f.posicao) < 1e-6]
                face = max([100 * abs((e.x - cx) if em_x_ else (e.y - cy)) + 100 * e.largura(
                    (1.0, 0.0) if em_x_ else (0.0, 1.0)) / 2.0 for e in sob], default=0.0)
                pernas.append(par.fator_ancoragem_tirante * lb - (eixo_perna - face))
            return _mais_proximo(max(pernas + [perna_minima_gancho(phi, par.aco) or 0.0]))

        if linhas:
            as_t = max(f.as_cm2 for f in (nec.faixas if quadrado else linhas))
        # o tirante x assenta na malha; o y, no x
        sobe = malha + (0.0 if em_x else phi_dir.get("tx", 0.0) / 10.0)

        def _perna_max(phi):
            return _meio_para_cima(h - emb - c - FOLGA_TIRANTE - phi / 10.0 - sobe)

        def _ancora(phi, _camadas):
            return perna_tqs(phi, reto, linhas, em_x) <= _perna_max(phi)
        if uniforme:
            # D-437: malha uniforme no lugar dos tirantes, na largura toda (a da gaiola), U assentado como o tirante
            as_m = max(nec.as_uniforme_x if em_x else nec.as_uniforme_y,
                       nec.as_dist_x if em_x else nec.as_dist_y, MIN_AS)
            phi_m, s_m, n_m = _malha(as_m, largura, par, par.bitola_min_inferior, par.s_max_inferior)
            todas = [SimpleNamespace(posicao=v) for v in
                     sorted({round(e.y if em_x else e.x, 6) for e in bloco.estacas})]
            perna_m = min(_perna_max(phi_m), perna_tqs(phi_m, reto, todas, em_x))
            tirantes.append(Peca(f"malha {d}", phi_m, n_m, s_m, (perna_m, reto, perna_m), as_req=as_m))
            if em_x:
                phi_dir["tx"] = phi_m
        if linhas:
            igual = _faixa_com_gaiola(as_t, min(_larg(f) for f in linhas), phi_g, s_g, par,
                                      _ancora if par.altura_dobra_tirante == "diminui bitola" else None)
        for f in linhas:
            phi, n, k = igual
            perna = min(_perna_max(phi), perna_tqs(phi, reto, linhas, em_x))
            if k == 1:
                tirantes.append(Peca(f"faixa {d}", phi, n, None, (perna, reto, perna), posicao=f.posicao, as_req=as_t))
            else:   # Q.9f5: ⌈n/2⌉ em baixo; o resto a ø + av acima, num U por dentro (como `armar`)
                n1 = (n + 1) // 2
                av = max(LIVRE_MIN, phi / 10.0, 0.5 * DMAX_AGREGADO)
                tirantes.append(Peca(f"faixa {d}", phi, n1, None, (perna, reto, perna), posicao=f.posicao,
                                     camadas=2, camada=1, as_req=as_t * n1 / n))
                perna_2 = perna - int(math.ceil(phi / 10.0 + av - 1e-9))
                tirantes.append(Peca(f"faixa {d}", phi, n - n1, None,
                                     (perna_2, reto - int(round(2 * recuo_segunda_camada(phi, LIVRE_MIN))), perna_2),
                                     posicao=f.posicao, camadas=2, camada=2, as_req=as_t * (n - n1) / n))
            if em_x:    # espessura da camada do tirante x (com a 2ª camada, ø + av acima), onde o y assenta
                esp = phi if k == 1 else 2 * phi + 10 * max(LIVRE_MIN, phi / 10.0, 0.5 * DMAX_AGREGADO)
                phi_dir["tx"] = max(phi_dir.get("tx", 0.0), esp)
        phi_dir[d] = phi_g
        pecas_dir[d] = tirantes + [Peca(f"gaiola {d}", phi_g, n_g, s_g, (perna_g, reto_g, perna_g), grupos=2,
                                       as_req=as_g)]
    pecas_dir["x"], pecas_dir["y"] = _pernas_iguais(pecas_dir["x"], pecas_dir["y"])
    pecas = [pele] + pecas_dir["x"] + pecas_dir["y"]
    if nec.arranque is not None:
        a = nec.arranque
        pecas.append(Peca("arranque", a.bitola, a.quantidade, None, (a.comprimento_cm,)))
    if nec.estribos is not None:
        e = nec.estribos
        pecas.append(Peca("estribo", e.bitola, e.quantidade, e.espacamento_cm, (e.comprimento_cm,)))
    numeradas = tuple(_numerar(pecas))
    return ArmacaoBloco(bloco.id, numeradas, tuple(nec.avisos) + avisos_corte_dobra(numeradas), False)


def _pernas_iguais(xs: list, ys: list) -> tuple[list, list]:
    """Eng. Rodrigo, 22/11/2026: «mantenha o comprimento dos tirantes iguais nas duas direções». Os U de baixo da
    mesma família, camada e bitola nas duas direções (faixa x e faixa y, malha x e malha y) ficam com a menor das
    pernas: a do y, que assenta sobre o x, pode sair até ø_x mais curta pelo limite da altura, e a do x não sobe além
    dela (a menor não passa do topo em nenhuma das duas). Com o mesmo reto (bloco quadrado), o mesmo C."""
    from dataclasses import replace

    def chave(p):
        return (p.familia.split()[0], p.camada, p.bitola)

    menor: dict = {}
    for p in xs + ys:
        if p.familia.split()[0] in ("faixa", "malha"):
            menor[chave(p)] = min(menor.get(chave(p), p.trechos[0]), p.trechos[0])

    def ajustar(lista, outra):
        com_par = {chave(q) for q in outra}
        saida = []
        for p in lista:
            k = chave(p)
            if k in menor and k in com_par and p.trechos[0] != menor[k]:
                m = menor[k]
                p = replace(p, trechos=(m,) + tuple(p.trechos[1:-1]) + (m,), comprimento=None)
            saida.append(p)
        return saida

    return ajustar(xs, ys), ajustar(ys, xs)


# limites usuais das centrais de corte e dobra e do transporte (Nakajima, Martins e Martins, Manual de boas práticas:
# montagem das armaduras, 2025, cap. 2): barra até 12 m; peça dobrada que caiba em 2,5 m numa direção (largura da
# carreta); estribo até 2 m de lado. Acima disso a peça é segmentada com emenda, decisão do engenheiro: só aviso.
LIMITE_BARRA_CM = 1200
LIMITE_DOBRADA_CM = 250
LIMITE_ESTRIBO_CM = 200


def avisos_corte_dobra(pecas) -> tuple[str, ...]:
    """Avisos das peças fora dos limites de corte, dobra e transporte (`LIMITE_*`)."""
    avisos = []
    for p in pecas:
        rotulo = f"N{p.marca}" if p.marca else p.familia
        if p.comprimento_cm > LIMITE_BARRA_CM:
            avisos.append(f"{rotulo}: barra de {p.comprimento_cm} cm, acima de {LIMITE_BARRA_CM} cm (corte e transporte);"
                          " segmentar com emenda")
        if len(p.trechos) == 3:                      # U: reto e pernas
            if min(p.trechos[1], max(p.trechos[0], p.trechos[2])) > LIMITE_DOBRADA_CM:
                avisos.append(f"{rotulo}: peça dobrada de {p.trechos[1]} × {max(p.trechos[0], p.trechos[2])} cm "
                              f"não cabe em {LIMITE_DOBRADA_CM} cm (largura da carreta)")
        if p.familia.startswith("estribo") and len(p.trechos) >= 2 and max(p.trechos[:2]) > LIMITE_ESTRIBO_CM:
            avisos.append(f"{rotulo}: estribo com lado acima de {LIMITE_ESTRIBO_CM} cm (dobradeira)")
    return tuple(dict.fromkeys(avisos))           # a mesma marca em várias linhas: um aviso só


def armar_bloco(bloco: Bloco, nec: Necessidades, par: Parametros = Parametros()) -> ArmacaoBloco:
    """O arranjo do bloco: 2 estacas em linha pela D-429 (prancha 007); 4 ou mais estacas em bloco retangular de lados
    paralelos a x e y pela D-433 (B10 da prancha 006); 3 ou mais estacas em bloco de contorno não retangular
    (triangular, 2-3, pentagonal, hexagonal) pela D-481 (modelo do escritório B2=B3=B22), e também o de 3 estacas fora
    de linha em contorno retangular (bloco livre, Q.9j, D-483 d); os demais pelo modelo de 14/11/2026."""
    tres_fora_da_linha = (len(bloco.estacas) == 3 and not em_linha_x(bloco))   # Q.9j: livre retangular de 3
    if len(bloco.estacas) >= 3 and (not _e_retangulo(bloco) or tres_fora_da_linha):
        from estructo.fundacoes.blocos.poligonal import armar_poligonal
        return armar_poligonal(bloco, nec, par)
    if em_linha_x(bloco) and all(f.direcao == "x" for f in nec.faixas):
        return armar_duas_estacas(bloco, nec, par)
    if len(bloco.estacas) >= ESTACAS_BLOCO_MAIOR_B10 and _e_retangulo(bloco) and (nec.flexivel or not em_grade(bloco)):
        return armar_maior(bloco, nec, par, uniforme=True)       # D-437: fora de grade, malha uniforme
    if len(bloco.estacas) >= ESTACAS_BLOCO_MAIOR_B10 and _e_retangulo(bloco) \
            and all(f.direcao in ("x", "y") for f in nec.faixas):
        try:
            return armar_maior(bloco, nec, par)
        except ForaDoDominio as erro:
            # D-2077 (OBRA-7, B10/B12 com pilar-parede): a faixa de 1,2·φ da estaca (22.7.4.1.1) não comporta o aço
            # nem em duas camadas → malha uniforme do fundo, como nos blocos fora de grade (D-437) e como o TQS
            if "não comporta" not in str(erro):
                raise
            arm = armar_maior(bloco, nec, par, uniforme=True)
            return replace(arm, avisos=tuple(arm.avisos) + (f"{erro}: armado com malha uniforme no fundo (D-2077)",))
    return armar(bloco, nec, par)


def _e_retangulo(bloco: Bloco) -> bool:
    """Contorno retangular de lados paralelos a x e y (o domínio do detalhe automático, D-249)."""
    try:
        x0, x1, y0, y1 = _retangulo(bloco)
    except ForaDoDominio:
        return False
    pts = {(round(p[0], 6), round(p[1], 6)) for p in bloco.contorno}
    return len(bloco.contorno) == 4 and pts == {(round(x, 6), round(y, 6)) for x in (x0, x1) for y in (y0, y1)}
