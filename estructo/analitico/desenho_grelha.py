"""GR.1 (pedido do Eng. Rodrigo, 15/12/2026): o desenho da grelha do pavimento como o do TQS (GRE####.DWG). Sem Qt.

O TQS desenha a grelha de cada planta no «desenho de dados» do Grelha-TQS (GRE####.DWG, aberto pela «Entrada gráfica de
grelhas» do EAG): as barras são linhas em planta, cada barra de laje com o texto identificador dela, os pilares em
contorno, os apoios e as articulações em blocos. O formato foi medido no GRE0004.DWG do EST-EDIFÍCIO-EXEMPLO-3D (Tipo,
TQS V26, 15/12/2026), lido com `tqs.dwg_r10`, e conferido contra o FOR0004.GRE e o FOR0004M.GRE da mesma rodada; o
texto da barra segue a convenção do manual do Grelha-TQS (docs.tqs.com.br, «Convenções», id 3873, parafraseada):
``b/h[I divisor][c carga][a caso c carga]…[T divisor]``, b e h em m, cargas em tf/m, caso 1 sem o prefixo «a».

Níveis e cores (tabela de níveis do GRE0004.DWG; a cor é o índice ACI, o mesmo que o TQS grava no DXF):

==== ===================================================== ====
nível conteúdo                                              cor
==== ===================================================== ====
1     nós livres (X) e apoios elásticos das vigas ($APOELA)  1
2     barras rígidas das vigas; textos ENG; blocos ART       2
4–6   barras de vigas: 4 + (nº da seção − 2) mod 3           5, 3, 41
11    cargas distribuídas nas vigas («.19», «.19(2)»)        11
74    contorno dos pilares                                   190
81    barras de lajes e o texto delas                        224
84    apoios elásticos das lajes ($ELA e «ELA…»)             3
85    barras rígidas das lajes («S1M2»)                      82
86    trechos de 1 cm «I40» das lajes junto das vigas        224
==== ===================================================== ====

Seções como no .GRE: 1 = rígida (material 2), 2 = flexível; as das vigas numeradas a partir de 3 na ordem do GREFOR
(vigas pelo número, cada uma do início ao fim; `_numerar_secoes_de_viga`). A viga muda de nível a cada seção (o TQS
alterna as cores nas vigas vizinhas). Alturas de texto do TQS, em m do desenho: 0,025 nas lajes, 0,05 nas cargas das vigas, 0,0083 no «S1M2», 0,013 no «ELA», 0,0075 no «ENG»; blocos na
escala 0,05. A letra do TQS é monoespaçada com a largura igual à altura (medido nos textos centrados das vigas).

Diferenças do Estructo, desenhadas como são (não se inventa o que o modelo não tem):
- a grelha do Estructo é a do Modelo IV dele (malha, vigas e molas próprias); o desenho mostra essa grelha com a
  convenção gráfica do TQS, não a do TQS;
- o trecho de 1 cm com «I40» que o TQS põe entre a laje e o eixo da viga (linha no nível 86, texto de h 0,000256 no 81)
  só aparece quando a grelha do Estructo tem o trecho plastificado curto (critério de plastificação); sem ele a laje
  chega ao eixo e nada se desenha (GR.2);
- textos de barra (laje, «S1M2») 0,1·h adiante da ponta e 0,1·h acima; «ENG» no sentido da barra, h adiante da ponta
  inicial ou terminando h antes da final, 0,25·h acima; o ART no nível da barra (GR.2, medido no GRE0004.DWG);
- a linha é a barra do desenho: as barras do Estructo seguidas, alinhadas e com o mesmo texto viram uma linha só, como
  no desenho do TQS (que é cortado nas interseções ao extrair);
- «ELA» com os números do Estructo (d e b do pilar fictício, altura do lance de baixo e os divisores G11), tirados
  dos coeficientes da mola (`medidas_g11`).
"""
from __future__ import annotations

import math
import re
from collections import defaultdict
from dataclasses import dataclass, field

from estructo.analitico import contrato as ct

TF = 9.80665                       # kN por tf (D-17): as cargas do desenho em tf/m, como no .GRE
TIPO = "grelha_tqs"                # `DocumentoDesenho.aplicacao["tipo"]`: a cor da tela é a do nível (`cor_do_nivel`)
ESCALA = 50                        # 1:N do documento; os textos do TQS estão em m e viram mm de papel por ela

# nível → (nome, cor ACI), da tabela de níveis do GRE0004.DWG
NIVEIS: dict[int, tuple[str, int]] = {
    1: ("Nós e apoios das vigas", 1),
    2: ("Barras rígidas e engastamentos", 2),
    4: ("Vigas (seções 5, 8, 11…)", 5),
    5: ("Vigas (seções 3, 6, 9…)", 3),
    6: ("Vigas (seções 4, 7, 10…)", 41),
    11: ("Cargas nas vigas", 11),
    74: ("Pilares", 190),
    81: ("Barras de lajes", 224),
    84: ("Apoios elásticos das lajes", 3),
    85: ("Barras rígidas das lajes", 82),
    86: ("Trechos plastificados das lajes (I40)", 224),
}
N_APOIO, N_RIGIDA, N_CARGA_VIGA, N_PILAR, N_LAJE, N_ELA, N_RIGIDA_LAJE = 1, 2, 11, 74, 81, 84, 85
H_LAJE, H_CARGA_VIGA, H_RIGIDA_LAJE, H_ELA, H_ENG = 0.025, 0.05, 0.05 / 6, 0.013, 0.0075  # m do desenho
N_LAJE_CURTA = 86                  # GR.2: o trecho de 1 cm «I40» da laje junto da viga (linha no 86, texto no 81)
H_LAJE_CURTA = 0.01 / 39           # 0,00025641: o texto do trecho de 1 cm, medido no GRE0004.DWG
COMPRIMENTO_CURTA = 0.02           # barra de laje plastificada até este comprimento vai no nível 86
AFASTA_TEXTO = 0.1                 # o texto de barra começa 0,1·h adiante da ponta e 0,1·h acima da linha (GRE0004)
ESCALA_BLOCO = 0.05
SECAO_RIGIDA, SECAO_FLEXIVEL, PRIMEIRA_SECAO_VIGA = 1, 2, 3


def cor_do_nivel(numero: int) -> int:
    """A cor ACI do nível no desenho da grelha (7, branco, fora da tabela): a do DXF, igual à do GRE####.DWG."""
    return NIVEIS.get(int(numero), ("", 7))[1]


# Cores na TELA: o editor gráfico de grelhas do TQS pinta as cores baixas como a tabela ACI (vigas 5 azul, 3 verde,
# 41 amarelo-alaranjado), mas 11, 190 e 224 saem verde, vermelho e ciano; os nós de apoio saem amarelos. Medidas na
# tela do editor com o GRE0004 do edifício-exemplo (notebook, 15/12/2026) e na figura do manual (D-2340).
COR_NA_TELA = {N_APOIO: 2, N_RIGIDA: 7, 4: 5, 5: 3, 6: 41, N_CARGA_VIGA: 3, N_PILAR: 1, N_LAJE: 4, N_ELA: 3,
               N_RIGIDA_LAJE: 82, N_LAJE_CURTA: 4}


def cor_na_tela(numero: int) -> int:
    """A cor ACI com que o nível aparece na tela (fundo preto), como no editor de grelhas do TQS."""
    return COR_NA_TELA.get(int(numero), 7)


def nivel_da_secao(numero_secao: int) -> int:
    """O nível da viga pela seção, como o TQS: 4 + (seção − 2) mod 3 (seção 3 → 5, 4 → 6, 5 → 4)."""
    return 4 + (int(numero_secao) - 2) % 3


def numero(v: float, casas: int = 3) -> str:
    """O número como o TQS escreve no desenho: sem o zero antes da vírgula e sem zeros à direita («.35», «.096», «1.2»,
    «-.05»). Zero vira «0»."""
    s = f"{abs(v):.{casas}f}".rstrip("0").rstrip(".")
    if s in ("", "0"):
        return "0"
    if s.startswith("0."):
        s = s[1:]
    return ("-" if v < 0 else "") + s


def texto_da_barra(b: float, h: float, cargas: list[float], divisor_flexao: float = 1.0,
                   divisor_torcao: float = 100.0) -> str:
    """O identificador da barra de laje: «b/h[I d]c q1[a2c q2]…[T t]» (manual do Grelha-TQS, «Convenções»). `cargas`
    em tf/m, do caso 1 em diante (caso sem carga fica fora; o caso 1 sai mesmo zerado se houver outro). I só com divisor
    diferente de 1; T só diferente de 100 (o padrão do TQS)."""
    s = f"{numero(b, 2)}/{numero(h, 2)}"
    if abs(divisor_flexao - 1.0) > 1e-6:
        s += f"I{numero(divisor_flexao, 2)}"
    if any(abs(q) > 5e-4 for q in cargas):
        for k, q in enumerate(cargas, 1):
            if k > 1 and abs(q) <= 5e-4:
                continue
            s += ("c" if k == 1 else f"a{k}c") + numero(q)
    if abs(divisor_torcao - 100.0) > 1e-6:
        s += f"T{numero(divisor_torcao, 2)}"
    return s


def texto_ela(largura: float, extensao: float, altura: float, divisor_rotacao: float, divisor_z: float) -> str:
    """«ELA d/b/H/rot/z» do apoio elástico da laje no pilar (manual do Grelha-TQS: largura do apoio, extensão, altura do
    pilar para a mola, divisor das molas de rotação e divisor da mola em Z). No GRE0004 do TQS, «ELA.18/.35/2.88/2/4»
    com o pilar fictício d = 0,18 (ao longo da barra) e b = 0,35 (a largura tributária): `largura` é o d."""
    return "ELA" + "/".join(numero(v, 2) for v in (largura, extensao, altura, divisor_rotacao, divisor_z))


# --- blocos do GRE (geometria do bloco na escala 1, medida no GRE0004.DWG) -----------------------------------------
_RAIOS = [((0.0, 0.0), (0.35 * math.cos(k * math.pi / 4), 0.35 * math.sin(k * math.pi / 4))) for k in range(8)]
_SETAS = [((0, 0), (1, 0)), ((1, 0), (0.833, -0.083)), ((1, 0), (0.833, 0.083)),
          ((0, 0), (0, 1)), ((0, 1), (0.083, 0.833)), ((0, 1), (-0.083, 0.833))]
_QUADRADO = [((-0.5, -0.5), (0.5, -0.5)), ((0.5, -0.5), (0.5, 0.5)), ((0.5, 0.5), (-0.5, 0.5)),
             ((-0.5, 0.5), (-0.5, -0.5))]
# bloco → (linhas, círculos (raio), nível das entidades; None = o nível de quem insere)
BLOCOS: dict[str, tuple[list, list, int | None]] = {
    "X": (_RAIOS, [], N_APOIO),                                   # nó livre
    "R": (_RAIOS, [0.5], N_APOIO),                                # restrição em Z
    "E": (_RAIOS, [0.5, 0.7], N_APOIO),                           # restrição em X, Y e Z
    "$APOELA": (_RAIOS + _QUADRADO + _SETAS, [], N_APOIO),        # apoio elástico (viga no pilar)
    "$ELA": (_RAIOS + _QUADRADO + _SETAS, [], N_ELA),             # apoio elástico da laje no pilar
    "ART": ([((-0.5, 0.0), (0.5, 0.0))], [0.5], None),            # articulação: no nível da barra (GR.2)
}


@dataclass
class Linha:
    nivel: int
    a: tuple[float, float]
    b: tuple[float, float]


@dataclass
class Circulo:
    nivel: int
    centro: tuple[float, float]
    raio: float


@dataclass
class Texto:
    nivel: int
    p: tuple[float, float]
    texto: str
    altura: float                  # m do desenho
    angulo: float = 0.0            # rad


@dataclass
class DesenhoGrelha:
    """As entidades do desenho, em m da planta, nos níveis do TQS."""
    linhas: list = field(default_factory=list)
    circulos: list = field(default_factory=list)
    textos: list = field(default_factory=list)

    def inserir(self, bloco: str, p, angulo: float = 0.0, nivel: int | None = None, escala: float = ESCALA_BLOCO):
        linhas, circulos, nivel_bloco = BLOCOS[bloco]
        n = nivel_bloco if nivel_bloco is not None else nivel
        c, s = math.cos(angulo), math.sin(angulo)

        def tr(q):
            return (p[0] + escala * (q[0] * c - q[1] * s), p[1] + escala * (q[0] * s + q[1] * c))
        for a, b in linhas:
            self.linhas.append(Linha(n, tr(a), tr(b)))
        for r in circulos:
            self.circulos.append(Circulo(n, tuple(p), escala * r))

    def niveis_usados(self) -> list[int]:
        return sorted({e.nivel for e in self.linhas + self.circulos + self.textos})


# --- montagem -------------------------------------------------------------------------------------------------------
def _dims(secao: ct.SecaoAnalitica | None) -> dict:
    return dict(secao.dimensoes) if secao is not None else {}


def _modificador(barra: ct.BarraAnalitica) -> tuple[float, float, float, float]:
    """(fA, fIy, fIz, fJ) do conjunto da grelha (1 em tudo sem modificador)."""
    for _nome, f in barra.modificadores:
        return f
    return (1.0, 1.0, 1.0, 1.0)


def _divisor(f: float, padrao: float) -> float:
    return 1.0 / f if f > 1e-12 else padrao


def _cargas_por_barra(snap: ct.AnalysisSnapshot) -> dict[str, list[float]]:
    """tf/m (para baixo positivo) por barra: [caso 1 = soma de todos, depois um por caso do snapshot, na ordem], como os
    casos do .GRE do TQS (1 «Todas permanentes e acidentais», 2 «Peso Próprio», 3 «Cargas permanentes», 4 «Cargas
    acidentais»). Só a carga uniforme na barra inteira (o trecho parcial vai no desenho como a do TQS: «Cd», GR.2)."""
    ordem = [c.id for c in snap.casos]
    soma: dict[str, list[float]] = defaultdict(lambda: [0.0] * (len(ordem) + 1))
    for c in snap.cargas:
        if c.trecho is not None or c.caso not in ordem:
            continue
        q = -c.q[2] / TF
        lista = soma[c.barra_id]
        lista[0] += q
        lista[ordem.index(c.caso) + 1] += q
    return soma


def _chave_natural(nome: str) -> tuple:
    """«V2» antes de «V10», «V2-2» logo depois de «V2»: a ordem dos números das vigas no modelador."""
    return tuple((0, int(t), "") if t.isdigit() else (1, 0, t.lower()) for t in re.findall(r"\d+|\D+", nome or ""))


def _forma_no_gre(s: ct.SecaoAnalitica) -> tuple:
    """O que o .GRE grava da seção: na T, bw, h, a mesa inteira bf = bw + abas e hf (a maior das abas), sem o lado da
    aba (a V7 do edifício-exemplo, aba à esquerda, e a V4, aba à direita, ambas bf .5138, têm a seção 9 no FOR0004.GRE);
    nas outras, a forma e as medidas."""
    dims = dict(s.dimensoes)
    if s.forma == "T" and "bw" in dims:
        bf = dims["bw"] + dims.get("b_esq", 0.0) + dims.get("b_dir", 0.0) + dims.get("bf", 0.0)
        hf = max(dims.get("hf_esq", 0.0), dims.get("hf_dir", 0.0), dims.get("hf", 0.0))
        return ("T", round(dims["bw"], 4), round(dims.get("h", 0.0), 4), round(bf, 4), round(hf, 4))
    return (s.forma, tuple(sorted((k, round(v, 4)) for k, v in s.dimensoes)))


def _cargas_parciais(snap: ct.AnalysisSnapshot, nos: dict) -> dict[str, list]:
    """Cargas distribuídas em trecho de barra (`CargaDistribuida.trecho`), por barra: [((x0, y0), (x1, y1), [q do caso 1
    = soma, q de cada caso]), …] em tf/m, os trechos iguais da mesma barra somados."""
    ordem = [c.id for c in snap.casos]
    por_trecho: dict[tuple, list[float]] = {}
    for c in snap.cargas:
        if c.trecho is None or c.caso not in ordem:
            continue
        lista = por_trecho.setdefault((c.barra_id, round(c.trecho[0], 4), round(c.trecho[1], 4)),
                                      [0.0] * (len(ordem) + 1))
        q = -c.q[2] / TF
        lista[0] += q
        lista[ordem.index(c.caso) + 1] += q
    barras = {b.id: b for b in snap.barras}
    saida: dict[str, list] = defaultdict(list)
    for (bid, s0, s1), valores in por_trecho.items():
        b = barras.get(bid)
        if b is None:
            continue
        a, c = nos[b.no_i], nos[b.no_j]
        L = math.dist(a, c) or 1.0
        u = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
        saida[bid].append(((a[0] + s0 * u[0], a[1] + s0 * u[1]), (a[0] + s1 * u[0], a[1] + s1 * u[1]),
                           [round(v, 3) for v in valores]))
    return saida


def _juntar_trechos(trechos: list) -> list:
    """Trechos de carga parcial seguidos (a ponta de um é o começo do outro), alinhados e com os mesmos valores numa
    linha só, como a carga da parede ao longo das barras seguidas da viga."""
    restantes = [(_legivel(a, b), v) for a, b, v in trechos]
    saida = []
    while restantes:
        (a, b), v = restantes.pop(0)
        mudou = True
        while mudou:
            mudou = False
            for k, ((c, d), w) in enumerate(restantes):
                if w != v:
                    continue
                if math.dist(b, c) < 1e-4 and abs((b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0])) < 1e-6:
                    b = d
                elif math.dist(d, a) < 1e-4 and abs((b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0])) < 1e-6:
                    a = c
                else:
                    continue
                restantes.pop(k)
                mudou = True
                break
        saida.append((a, b, v))
    return saida


def _numerar_secoes_de_viga(snap: ct.AnalysisSnapshot, nomes_vigas: dict | None = None) -> dict[str, int]:
    """Número da seção do .GRE de cada barra de viga (id da barra → nº), a partir da 3, na ordem do TQS (GR.2).

    O GREFOR numera as seções ao gerar as barras: as vigas na ordem dos números delas (V1, V2, …) e cada viga do início
    para o fim; uma seção nova a cada combinação ainda não vista de forma, medidas e divisores de flexão e de torção.
    Medido no FOR0004.GRE do modelo-padrão (Cobertura, V26): as barras 1–12 (V1 a V4, horizontais de cima para baixo)
    levam as seções 3 e 4 (T de mesa .43 e .72, T100); a curva V5 a seção 5, que só muda de 3 no divisor da torção
    (6,67), e a ponta reta dela a 6. A cor da viga segue a seção (`nivel_da_secao`), por isso a ordem importa.
    `nomes_vigas`: id da viga → nome; sem ele, as vigas na ordem em que aparecem no snapshot."""
    secoes = {s.id: s for s in snap.secoes}
    vigas = [b for b in snap.barras if b.tipo == "grelha_viga"]
    primeira = {}
    for k, b in enumerate(vigas):
        primeira.setdefault(b.origem[0].elemento_id if b.origem else b.id, k)

    def ordem(par):
        k, b = par
        o = b.origem[0] if b.origem else None
        viga = o.elemento_id if o is not None else b.id
        nome = (nomes_vigas or {}).get(viga)
        grupo = (0, _chave_natural(nome), 0) if nome else (1, (), primeira[viga])
        return (grupo, viga, o.intervalo[0] if o is not None and o.intervalo else 0.0, k)

    numeros: dict[tuple, int] = {}
    saida: dict[str, int] = {}
    for _k, b in sorted(enumerate(vigas), key=ordem):
        s = secoes.get(b.secao_id)
        forma = _forma_no_gre(s) if s is not None else (b.secao_id,)
        f = _modificador(b)
        chave = (forma, round(_divisor(f[1], 1.0), 3), round(_divisor(f[3], 100.0), 3))
        saida[b.id] = numeros.setdefault(chave, PRIMEIRA_SECAO_VIGA + len(numeros))
    return saida


def _cadeias(barras: list, nos: dict, chave) -> list[list[tuple[str, str]]]:
    """Barras seguidas, alinhadas e com a mesma `chave(barra)` numa cadeia só: lista de (nó, nó) na ordem."""
    por_no: dict[str, list] = defaultdict(list)
    for b in barras:
        por_no[b.no_i].append(b)
        por_no[b.no_j].append(b)

    def direcao(b, de):
        a, c = (b.no_i, b.no_j) if de == b.no_i else (b.no_j, b.no_i)
        (x0, y0), (x1, y1) = nos[a], nos[c]
        L = math.hypot(x1 - x0, y1 - y0) or 1.0
        return (x1 - x0) / L, (y1 - y0) / L

    def seguinte(b, no):
        """A barra que continua `b` além de `no`: mesma chave, alinhada e única."""
        d = direcao(b, no)                         # de `no` para dentro de b
        k = chave(b)
        candidatas = [o for o in por_no[no] if o is not b and chave(o) == k
                      and abs(d[0] * direcao(o, no)[0] + d[1] * direcao(o, no)[1] + 1.0) < 1e-6]
        return candidatas[0] if len(candidatas) == 1 else None

    usadas: set[str] = set()
    saida = []
    for b in barras:
        if b.id in usadas:
            continue
        # anda para trás até a ponta da cadeia
        atual, no = b, b.no_i
        vistos = {b.id}
        while True:
            o = seguinte(atual, no)
            if o is None or o.id in vistos:
                break
            vistos.add(o.id)
            no = o.no_j if o.no_i == no else o.no_i
            atual = o
        cadeia = []
        inicio = no
        while atual is not None and atual.id not in usadas:
            usadas.add(atual.id)
            fim = atual.no_j if atual.no_i == inicio else atual.no_i
            cadeia.append((inicio, fim))
            o = seguinte(atual, fim)
            atual, inicio = o, fim
        saida.append(cadeia)
    return saida


def _legivel(a, b) -> tuple:
    """A linha no sentido de leitura do TQS: da esquerda para a direita e, na vertical, de baixo para cima."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    if dx < -1e-9 or (abs(dx) <= 1e-9 and dy < 0):
        return b, a
    return a, b


def _texto_na_ponta(nivel, a, b, texto, altura) -> Texto:
    """Texto de barra no início da linha a→b, como no GRE0004.DWG: 0,1·h adiante e 0,1·h à esquerda do sentido (laje
    «.35/.12c…» na linha (.01; .35)→ em (.0125; .3525); «S1M2» de (.1; 4.9) para (.01; 4.9) em (.09917; 4.89917), a
    180°)."""
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    u, n = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))
    k = AFASTA_TEXTO * altura
    return Texto(nivel, (a[0] + k * (u[0] + n[0]), a[1] + k * (u[1] + n[1])), texto, altura, ang)


def _texto_eng(p_i, p_j, ponta: str, texto: str) -> Texto:
    """«ENG…» na ponta da barra, no sentido dela (nó inicial → final, como o TQS grava a barra): na inicial, h adiante;
    na final, terminando h antes; sempre 0,25·h à esquerda (GRE0004: barra (0; 0)→(4,4; 0), «ENG.90» em (.0075;
    .001875) e (4.3475; .001875); a da extensão, de (9,5; 12) para (9,5; 10,53), a 270° em (9.501875; 10.5825))."""
    ang = math.atan2(p_j[1] - p_i[1], p_j[0] - p_i[0])
    u, n = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))
    h = H_ENG
    if ponta == "i":
        base, k = p_i, h
    else:
        base, k = p_j, -(len(texto) * h + h)
    return Texto(N_RIGIDA, (base[0] + k * u[0] + 0.25 * h * n[0], base[1] + k * u[1] + 0.25 * h * n[1]), texto, h, ang)


def _texto_centrado(nivel, a, b, texto, altura, acima: float) -> Texto:
    """Texto no meio da linha, `acima` × altura afastado dela (à esquerda do sentido), letra monoespaçada do TQS."""
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    u, n = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))
    meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    meia = len(texto) * altura / 2
    p = (meio[0] - meia * u[0] + acima * altura * n[0], meio[1] - meia * u[1] + acima * altura * n[1])
    return Texto(nivel, p, texto, altura, ang)


def montar(snap: ct.AnalysisSnapshot, pilares: list | None = None, apoios_laje: dict | None = None,
           nomes_vigas: dict | None = None) -> DesenhoGrelha:
    """O desenho da grelha de um pavimento a partir do snapshot carregado (`grelha.carregada`). `pilares`: contornos
    [(x, y), …] dos pilares da planta (nível 74). `apoios_laje`: nó → (largura, extensão, altura) do apoio elástico
    G11, para o texto «ELA» (sem ele, só os divisores)."""
    d = DesenhoGrelha()
    nos = {n.id: (n.x, n.y) for n in snap.nos}
    secoes = {s.id: s for s in snap.secoes}
    cargas = _cargas_por_barra(snap)
    n_casos = len(snap.casos) + 1
    sem_carga = [0.0] * n_casos
    num_secao = _numerar_secoes_de_viga(snap, nomes_vigas)

    def q(b):
        return tuple(round(v, 3) for v in cargas.get(b.id, sem_carga))

    # pilares
    for poli in pilares or []:
        for i, a in enumerate(poli):
            d.linhas.append(Linha(N_PILAR, tuple(a), tuple(poli[(i + 1) % len(poli)])))

    lajes = [b for b in snap.barras if b.tipo == "grelha_laje"]
    vigas = [b for b in snap.barras if b.tipo == "grelha_viga"]
    rigidas = [b for b in snap.barras if b.tipo == "elo_rigido"]
    tipos_no: dict[str, set] = defaultdict(set)
    for b in snap.barras:
        tipos_no[b.no_i].add(b.tipo)
        tipos_no[b.no_j].add(b.tipo)

    # lajes: uma linha por cadeia, com o texto na ponta de início
    def texto_laje(b):
        s = _dims(secoes.get(b.secao_id))
        f = _modificador(b)
        return texto_da_barra(b.largura_tributaria or s.get("b", 0.0), s.get("h", 0.0), list(q(b)),
                              _divisor(f[1], 1.0), _divisor(f[3], 100.0))
    textos_laje = {b.id: texto_laje(b) for b in lajes}
    por_id = {b.id: b for b in snap.barras}
    for cadeia in _cadeias(lajes, nos, lambda b: textos_laje[b.id]):
        a, b = _legivel(nos[cadeia[0][0]], nos[cadeia[-1][1]])
        primeira = _barra_entre(por_id, lajes, cadeia[0])
        # GR.2: o trecho plastificado curto junto da viga (o «I40» de 1 cm do TQS) vai no nível 86 e o texto dele, no 81,
        # quase invisível; só quando o modelo tem esse trecho (critério de plastificação), nunca desenhado à toa
        curta = len(cadeia) == 1 and math.dist(a, b) <= COMPRIMENTO_CURTA + 1e-9 and \
            _divisor(_modificador(primeira)[1], 1.0) > 1.0 + 1e-6
        d.linhas.append(Linha(N_LAJE_CURTA if curta else N_LAJE, a, b))
        d.textos.append(_texto_na_ponta(N_LAJE, a, b, textos_laje[primeira.id], H_LAJE_CURTA if curta else H_LAJE))

    nivel_barra: dict[str, int] = {b.id: N_LAJE for b in lajes}
    # vigas: uma linha por cadeia de mesma seção e mesma carga, no nível da seção, com as cargas no meio
    for cadeia in _cadeias(vigas, nos, lambda b: (num_secao[b.id], q(b))):
        a, b = _legivel(nos[cadeia[0][0]], nos[cadeia[-1][1]])
        primeira = _barra_entre(por_id, vigas, cadeia[0])
        d.linhas.append(Linha(nivel_da_secao(num_secao[primeira.id]), a, b))
        for par in cadeia:
            nivel_barra[_barra_entre(por_id, vigas, par).id] = nivel_da_secao(num_secao[primeira.id])
        valores = q(primeira)
        acima = 0.25
        for k, v in enumerate(valores, 1):
            if abs(v) <= 5e-4:
                continue
            d.textos.append(_texto_centrado(N_CARGA_VIGA, a, b, numero(v, 2) + ("" if k == 1 else f"({k})"),
                                            H_CARGA_VIGA, acima))
            acima += 1.25

    # GR.2: cargas parciais das vigas (parede sobre um trecho): o «Cd» do manual do Grelha-TQS («Convenções»: «a2 Cd
    # .50», distribuída num trecho da barra), no nível 11 como as cargas das vigas, centrado no trecho, do lado de baixo da
    # linha (o de cima é o da carga uniforme), com um tique de h em cada ponta do trecho. Hipótese de posição (o GRE0004 do exemplo não tem carga parcial): a mesma
    # das cargas uniformes, com o trecho marcado (D-2341)
    parciais = _cargas_parciais(snap, nos)
    trechos = [t for b in vigas for t in parciais.get(b.id, [])]
    for a, b, valores in _juntar_trechos(trechos):
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        n = (math.sin(ang) * H_CARGA_VIGA, -math.cos(ang) * H_CARGA_VIGA)
        for p in (a, b):                                           # tiques nas pontas do trecho, do lado do texto
            d.linhas.append(Linha(N_CARGA_VIGA, p, (p[0] + n[0], p[1] + n[1])))
        acima = -1.25                                              # do outro lado da linha: não cobre a uniforme
        for k, v in enumerate(valores, 1):
            if abs(v) <= 5e-4:
                continue
            d.textos.append(_texto_centrado(N_CARGA_VIGA, a, b, "Cd" + numero(v, 2) + ("" if k == 1 else f"({k})"),
                                            H_CARGA_VIGA, acima))
            acima -= 1.25

    # pontas das vigas com engastamento parcial ou articulação: bloco ART 3 cm para dentro, no nível da barra, e o texto
    # ENG (fator de engastamento) no nível 2, no sentido da barra (GRE0004: ART da viga da seção 3 no nível 5)
    for b in vigas + lajes:
        pi, pj = nos[b.no_i], nos[b.no_j]
        for ponta, p0, p1 in (("i", pi, pj), ("j", pj, pi)):
            fat = _fator_ponta(b, ponta)
            if fat is None:
                continue
            L = math.dist(p0, p1) or 1.0
            u = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
            d.inserir("ART", (p0[0] + 0.03 * u[0], p0[1] + 0.03 * u[1]), math.atan2(pj[1] - pi[1], pj[0] - pi[0]),
                      nivel=nivel_barra.get(b.id, N_RIGIDA))
            if fat > 0:
                d.textos.append(_texto_eng(pi, pj, ponta, "ENG" + f"{fat:.2f}".lstrip("0")))   # «ENG.90»

    apoiados = {v.no for v in snap.vinculos}
    # barras rígidas: das vigas no nível 2; das lajes no 85, com «S1M2» (seção 1, material 2 do .GRE)
    for b in rigidas:
        p0, p1 = nos[b.no_i], nos[b.no_j]
        de_laje = ("grelha_viga" not in tipos_no[b.no_i] and "grelha_viga" not in tipos_no[b.no_j]) and \
            ("grelha_laje" in tipos_no[b.no_i] or "grelha_laje" in tipos_no[b.no_j])
        if de_laje:
            if b.no_i in apoiados and b.no_j not in apoiados:      # da ponta da laje para o apoio, como o TQS grava
                p0, p1 = p1, p0
            d.linhas.append(Linha(N_RIGIDA_LAJE, p0, p1))
            d.textos.append(_texto_na_ponta(N_RIGIDA_LAJE, p0, p1, "S1M2", H_RIGIDA_LAJE))
        else:
            d.linhas.append(Linha(N_RIGIDA, p0, p1))

    # apoios
    vinc_no = {}
    for v in snap.vinculos:
        vinc_no[v.no] = v
        p = nos.get(v.no)
        if p is None:
            continue
        motivo = v.origem[0].motivo if v.origem else ""
        if motivo == "apoio_laje_grelha":
            ang = _angulo_saindo(v.no, snap.barras, nos)
            d.inserir("$ELA", p, ang)
            regra = v.mola_regra
            rot, z = (regra.redmol, regra.redmol_z or 0.0) if regra is not None else (0.0, 0.0)
            larg, ext, alt = (apoios_laje or {}).get(v.no) or medidas_g11(regra, _largura_no(v.no, lajes))
            d.textos.append(Texto(N_ELA, (p[0] + 0.012, p[1] - 0.012), texto_ela(ext, larg, alt, rot, z), H_ELA))
        elif v.mola_regra is not None or v.molas:
            d.inserir("$APOELA", p)
        elif all(v.restricoes[:3]):
            d.inserir("E", p)
        elif v.restricoes[2]:
            d.inserir("R", p)
    # nós livres nas pontas das barras rígidas das vigas (o «X» do TQS)
    for b in rigidas:
        for no in (b.no_i, b.no_j):
            if no not in vinc_no and "grelha_viga" in tipos_no[no]:
                d.inserir("X", nos[no])
                vinc_no[no] = None
    return d


def _largura_no(no: str, lajes) -> float:
    """A largura tributária da barra de laje que chega ao nó (o b do pilar fictício do G11 na maciça, D-186)."""
    return next((b.largura_tributaria or 0.0 for b in lajes if no in (b.no_i, b.no_j)), 0.0)


def medidas_g11(regra: ct.MolaLigacao | None, largura: float) -> tuple[float, float, float]:
    """(largura b, extensão d, altura H) do pilar fictício do G11 tiradas dos coeficientes da mola (as fórmulas de
    `grelha._Gerador._coef_g11`, com E = 1): kz = b·d/(H·gz); na direção da barra kt = 4·m·d·b³/(12·H·grot) e, na outra,
    kn + kz·(d/2)² com kn = 4·m·b·d³/(12·H·grot); m = 2 com lance de cima, 1 sem. `largura` (a tributária da barra)
    escolhe m; quando não fecha com 1 nem 2 (nervurada: b é a alma), m = 2 e b sai do kt. (0, 0, 0) sem mola calculada."""
    if regra is None or not regra.coeficientes:
        return (0.0, 0.0, 0.0)
    k = {(a, b): v for a, b, v in regra.coeficientes}
    kz, rx, ry = k.get(("UZ", "UZ"), 0.0), k.get(("RX", "RX"), 0.0), k.get(("RY", "RY"), 0.0)
    grot, gz = regra.redmol or 1.0, regra.redmol_z or 1.0
    if kz <= 0:
        return (0.0, 0.0, 0.0)
    along_x = abs(k.get(("UZ", "RY"), 0.0)) > abs(k.get(("UZ", "RX"), 0.0))
    kt, outro = (rx, ry) if along_x else (ry, rx)
    a = gz / (3.0 * grot)                     # kt/kz = a·m·b²; (outro)/kz = d²·(a·m + 1/4)
    m = 2.0
    if largura > 0:
        m_lido = kt / kz / (a * largura ** 2)
        m = 1.0 if abs(m_lido - 1.0) < 0.05 else 2.0
        b = largura if min(abs(m_lido - 1.0), abs(m_lido - 2.0)) < 0.05 else math.sqrt(kt / kz / (a * m))
    else:
        b = math.sqrt(kt / kz / (a * m))
    d_ = math.sqrt(max(outro / kz / (a * m + 0.25), 0.0))
    h = b * d_ / (kz * gz)
    return (b, d_, h)


def _barra_entre(por_id: dict, barras: list, par: tuple[str, str]):
    a, b = par
    for x in barras:
        if {x.no_i, x.no_j} == {a, b}:
            return x
    raise KeyError(par)


def _fator_ponta(b: ct.BarraAnalitica, ponta: str) -> float | None:
    """Fator de engastamento da ponta (0 articulada … 1 engastada), ou None se a ponta é contínua: o momento imposto
    (AT.2c), a articulação do trecho (AT.1), a fixidez (D-2010) ou a liberação do giro."""
    for campo in ("momento_imposto", "articulacao", "fixidez"):
        v = getattr(b, f"{campo}_{ponta}")
        if v:
            return float(v[0])
    lib = b.liberacoes_i if ponta == "i" else b.liberacoes_j
    if len(lib) >= 5 and lib[4]:
        return 0.0
    return None


def _angulo_saindo(no: str, barras, nos) -> float:
    """O ângulo da barra de laje que chega ao nó, no sentido de quem sai dele para fora (o $ELA aponta para a laje)."""
    for b in barras:
        if b.tipo in ("grelha_laje", "elo_rigido") and no in (b.no_i, b.no_j):
            outro = b.no_j if b.no_i == no else b.no_i
            p0, p1 = nos[no], nos[outro]
            return math.atan2(p0[1] - p1[1], p0[0] - p1[0])
    return 0.0


def pilares_da_planta(edificio, pavimento_id: str, snap: ct.AnalysisSnapshot, ocorrencia: int = 1) -> list[list]:
    """Os contornos dos pilares em que a grelha apoia (os das origens dos apoios e das barras rígidas), no corte do
    topo do lance que chega à planta, como o gerador da grelha (`grelha._Gerador._ler_pilares`)."""
    from estructo.geometria.solidos import contorno_do_pilar
    from estructo.modelo import pavimento_tipo as pt
    ids = {o.elemento_id for v in snap.vinculos for o in v.origem if o.papel == "apoio"}
    ids |= {o.elemento_id for b in snap.barras if b.tipo == "elo_rigido" for o in b.origem}
    saida = []
    for pilar in getattr(edificio, "pilares", []):
        if pilar.id not in ids:
            continue
        try:
            p = pt.ler(pilar, pavimento_id, ocorrencia)
            lance = p.lance(pavimento_id)
            if lance is None:
                continue
            saida.append([tuple(map(float, q)) for q in contorno_do_pilar(p, lance, topo=True)])
        except (AttributeError, ValueError, TypeError):
            continue                          # pilar sem lance legível na planta: o desenho segue sem o contorno
    return saida


def desenho_do_pavimento(projeto, edificio, pavimento_id: str, ocorrencia: int = 1) -> DesenhoGrelha:
    """O desenho da grelha do pavimento (a grelha carregada do Modelo IV, `grelha.carregada`)."""
    from estructo.analitico import grelha
    snap = grelha.carregada(projeto, edificio, pavimento_id, ocorrencia)
    pav = next((p for p in getattr(edificio, "pavimentos", []) if p.id == pavimento_id), None)
    nomes = {v.id: v.nome for v in getattr(pav, "vigas", []) or []}
    return montar(snap, pilares_da_planta(edificio, pavimento_id, snap, ocorrencia), nomes_vigas=nomes)


# --- saídas ---------------------------------------------------------------------------------------------------------
def para_documento(d: DesenhoGrelha, nome: str = "Desenho da grelha"):
    """O desenho como `DocumentoDesenho` (tipo «grelha_tqs», níveis do TQS travados: a tela só mostra) para a vista
    de desenho do Estructo; textos em mm de papel na escala 1:`ESCALA`."""
    from estructo.desenho import detalhes_tipicos as dt
    from estructo.desenho import documento as dd
    from estructo.modelo.elementos import DesenhoPlanta
    niveis = [dd.NivelDesenho(n, NIVEIS.get(n, (f"Nível {n}", 7))[0], True, True) for n in d.niveis_usados()]
    doc = dd.DocumentoDesenho(tipo=TIPO, nome=nome, escala=ESCALA, niveis=niveis, aplicacao={"tipo": TIPO})
    for ln in d.linhas:
        doc.objetos.append(dd.ObjetoDesenho(ln.nivel, dt.Primitiva("Linha", [tuple(ln.a), tuple(ln.b)])))
    for c in d.circulos:
        doc.objetos.append(dd.ObjetoDesenho(c.nivel, dt.Primitiva("Círculo", [tuple(c.centro)], raio=c.raio)))
    for t in d.textos:
        doc.objetos.append(dd.ObjetoDesenho(t.nivel, anotacao=DesenhoPlanta(
            "Texto", pontos=[tuple(t.p)], texto=t.texto, altura_texto=t.altura * 1000.0 / ESCALA, angulo=t.angulo)))
    return doc


def gravar_dxf(d: DesenhoGrelha, caminho) -> None:
    """DXF como o que o TQS exporta do GRE####.DWG: camada = número do nível, cor da camada = a do nível, em m."""
    import ezdxf
    dxf = ezdxf.new("R2000")
    for n in d.niveis_usados():
        dxf.layers.add(str(n), color=cor_do_nivel(n))
    msp = dxf.modelspace()
    for ln in d.linhas:
        msp.add_line(ln.a, ln.b, dxfattribs={"layer": str(ln.nivel)})
    for c in d.circulos:
        msp.add_circle(c.centro, c.raio, dxfattribs={"layer": str(c.nivel)})
    for t in d.textos:
        msp.add_text(t.texto, dxfattribs={"layer": str(t.nivel), "height": t.altura, "insert": t.p,
                                          "rotation": math.degrees(t.angulo)})
    dxf.saveas(str(caminho))
