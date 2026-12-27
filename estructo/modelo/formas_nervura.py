"""K.3d3a: catálogo de fôrmas de laje nervurada e treliçada. Sem Qt.

Decisão do Eng. Rodrigo em 12/11/2026: a geometria das lajes nervuradas e treliçadas vem de um catálogo de fôrmas,
como no TQS (a laje escolhe a fôrma e a capa; a nervura sai da fôrma). Este módulo guarda a estrutura da fôrma e a
geometria da nervura; as fôrmas do catálogo (dimensões de fabricante) entram quando o Eng. Rodrigo mandar a lista,
sem valor inventado (D-95).

Fôrma (cubeta ou enchimento) por direção: intereixo das nervuras e largura do vazio embaixo (na face inferior da
laje) e em cima (junto da capa), todos medidos na perpendicular às nervuras daquela direção. A nervura é o trapézio
entre dois vazios: largura `intereixo − vazio_inferior` embaixo e `intereixo − vazio_superior` em cima. Unidirecional
(treliçada, ou nervurada numa direção só): só a direção x tem nervura; a direção y fica com intereixo 0.

Seção T de uma nervura (para a barra da grelha e a rigidez): trapézio da nervura mais a capa com a largura do
intereixo. Área, centroide e inércia pela soma das partes com translação de eixos (Steiner); trapézio de bases b1 e b2
e altura h: centroide h(b1 + 2 b2) / (3 (b1 + b2)) e inércia própria h³ (b1² + 4 b1 b2 + b2²) / (36 (b1 + b2))
(propriedades de figuras planas, p. ex. Beer e Johnston, Mecânica Vetorial para Engenheiros: Estática, apêndice de
momentos de inércia). Mesa colaborante igual ao intereixo: hipótese a conferir com a NBR 6118 e o TQS (D-95).
Unidades: m.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from itertools import pairwise

TIPOS = ("bidirecional", "unidirecional")
DIRECOES = ("x", "y")


@dataclass
class FormaNervura:
    nome: str = ""
    fabricante: str = ""
    tipo: str = TIPOS[0]
    altura: float = 0.0                 # m, altura da fôrma (nervura abaixo da capa)
    intereixo_x: float = 0.0            # m, entre eixos das nervuras que correm em x (medido em y)
    vazio_inferior_x: float = 0.0       # m
    vazio_superior_x: float = 0.0       # m
    intereixo_y: float = 0.0            # m, entre eixos das nervuras que correm em y (medido em x); 0 = sem nervura
    vazio_inferior_y: float = 0.0       # m
    vazio_superior_y: float = 0.0       # m
    # P.14 (enchimentos): comprimento de um bloco de enchimento ao longo das nervuras em x (treliçada: lajota ou EPS do
    # catálogo, ENCHTRE do TQS); 0 = vazio contínuo ou cubeta (bidirecional: a extensão em x vem de `vazio_*_y`)
    comprimento: float = 0.0
    # VI.11z26 (D-2355): volume de um vazio inteiro pela tabela do fabricante (m³; o último campo do FABNER.DAT do TQS,
    # o 3º número do INER da NERV no LDF); 0 = sem tabela. Só o critério `grelha_pp_nervurada_tqs` o usa: o
    # somatório segue com o volume calculado (`volume_do_vazio`)
    volume_vazio: float = 0.0
    # D-3894: inércia da T de uma nervura com a capa pela tabela do fabricante (m⁴; os dois números anteriores do FABNER.DAT, os
    # dois primeiros do INER da NERV no LDF) por direção em que a nervura corre, e a capa a que se referem (m); 0 = sem tabela
    inercia_x: float = 0.0
    inercia_y: float = 0.0
    capa_inercia: float = 0.0
    # CT.3 (D-2541): calha transversal do bloco da treliçada em cada ponta (m; coluna 5 do ENCHTRE.DAT, 4,5 cm nos blocos
    # bidirecionais). Entre dois blocos fica a nervura transversal de 2 · calha, sobre a aba de altura da base da vigota
    calha: float = 0.0


@dataclass(frozen=True)
class SecaoNervura:
    direcao: str
    bw_inferior: float
    bw_superior: float
    altura_total: float
    largura_mesa: float
    area: float                         # m², de uma nervura com a capa do intereixo
    centroide: float                    # m, a partir da face inferior
    inercia: float                      # m⁴, em torno do eixo horizontal pelo centroide

    @property
    def bw_medio(self) -> float:
        return (self.bw_inferior + self.bw_superior) / 2

    @property
    def area_por_metro(self) -> float:
        return self.area / self.largura_mesa

    @property
    def inercia_por_metro(self) -> float:
        return self.inercia / self.largura_mesa


def _medidas(forma: FormaNervura, direcao: str) -> tuple[float, float, float]:
    if direcao not in DIRECOES:
        raise ValueError(f"direção {direcao!r}: use x ou y")
    return (getattr(forma, f"intereixo_{direcao}"), getattr(forma, f"vazio_inferior_{direcao}"),
            getattr(forma, f"vazio_superior_{direcao}"))


def tem_nervura(forma: FormaNervura, direcao: str) -> bool:
    return direcao == "x" or (forma.tipo == "bidirecional" and _medidas(forma, direcao)[0] > 0)


def validar_forma(forma: FormaNervura) -> list[str]:
    """Erros da fôrma (lista vazia = válida)."""
    erros = []
    if forma.tipo not in TIPOS:
        erros.append(f"{forma.nome}: tipo {forma.tipo!r} (use {', '.join(TIPOS)})")
    if not forma.altura > 0:
        erros.append(f"{forma.nome}: altura da fôrma deve ser maior que zero")
    if not forma.comprimento >= 0:
        erros.append(f"{forma.nome}: comprimento do bloco de enchimento negativo")
    if not forma.volume_vazio >= 0:
        erros.append(f"{forma.nome}: volume do vazio da tabela negativo")
    if not (forma.inercia_x >= 0 and forma.inercia_y >= 0 and forma.capa_inercia >= 0):
        erros.append(f"{forma.nome}: inércia da nervura da tabela negativa")
    if not forma.calha >= 0 or (forma.calha > 0 and (forma.tipo != "unidirecional" or not forma.comprimento > 0)):
        erros.append(f"{forma.nome}: calha transversal só no bloco da treliçada, com comprimento e sem valor negativo")
    for d in DIRECOES:
        if d == "y" and forma.tipo != "bidirecional":
            continue
        e, a_inf, a_sup = _medidas(forma, d)
        if not e > 0:
            erros.append(f"{forma.nome}: intereixo em {d} deve ser maior que zero")
            continue
        if not (0 <= a_inf < e and 0 <= a_sup < e):
            erros.append(f"{forma.nome}: em {d}, o vazio deve ser menor que o intereixo (nervura com largura)")
    return erros


def secao_da_nervura(forma: FormaNervura, direcao: str, capa: float) -> SecaoNervura | None:
    """Seção T de uma nervura da direção (com a capa de espessura `capa`), ou None se a direção não tem nervura."""
    if not capa > 0:
        raise ValueError("a capa deve ter espessura maior que zero")
    erros = validar_forma(forma)
    if erros:
        raise ValueError("; ".join(erros))
    if not tem_nervura(forma, direcao):
        return None
    e, a_inf, a_sup = _medidas(forma, direcao)
    b1, b2, h = e - a_inf, e - a_sup, forma.altura
    area_t = (b1 + b2) / 2 * h
    z_t = h * (b1 + 2 * b2) / (3 * (b1 + b2))
    i_t = h ** 3 * (b1 * b1 + 4 * b1 * b2 + b2 * b2) / (36 * (b1 + b2))
    area_c = e * capa
    z_c = h + capa / 2
    i_c = e * capa ** 3 / 12
    area = area_t + area_c
    zc = (area_t * z_t + area_c * z_c) / area
    inercia = i_t + area_t * (zc - z_t) ** 2 + i_c + area_c * (z_c - zc) ** 2
    return SecaoNervura(direcao, b1, b2, h + capa, e, area, zc, inercia)


def secao_transversal_da_calha(forma: FormaNervura, capa: float, altura_aba: float) -> SecaoNervura | None:
    """CT.3 (D-2541): seção T da nervura transversal que os blocos com calha formam: alma 2 · calha, mesa = passo dos
    blocos (comprimento + 2 · calha) e altura total da laje menos a aba (a da base da vigota), como o .GRE do TQS V26
    (sonda EST-OP-TRE-BIDIR: 9 × 13 com mesa 58 × 4 no H12/40/49 com capa 4; vigota de 4 cm, 9 × 12). None sem calha ou
    com a aba da altura do bloco."""
    hn = forma.altura - altura_aba
    if not forma.calha > 0 or validar_forma(forma) or not hn > 0:
        return None
    vazio = forma.comprimento
    t = FormaNervura(forma.nome, forma.fabricante, "unidirecional", hn, vazio + 2 * forma.calha, vazio, vazio)
    return secao_da_nervura(t, "x", capa)


def inercia_da_tabela(forma: FormaNervura, direcao: str, capa: float) -> float:
    """D-3894: a inércia (m⁴) da tabela do fabricante para a nervura que corre em `direcao`, 0 sem ela ou com outra capa (a tabela
    vale para uma capa só)."""
    if abs(forma.capa_inercia - capa) > 1e-6:
        return 0.0
    return getattr(forma, f"inercia_{direcao}")


def volume_da_tabela(forma: FormaNervura) -> float:
    """D-3858: o volume de um vazio da tabela do fabricante (m³), 0 sem ele ou quando não é o desta forma: mais de 10 % acima do vazio
    desenhado (no FABNER.DAT do TQS as fôrmas chegam a 7 %). Na OBRA-6 (LDF do TQS V25) a NERV de intereixo 61 × 61 e HN 25 traz no
    INER os 106 000 cm³ da Atex 800, contra 55 200 do vazio, e o FOR*M.GRE põe 0,116 tf/m na nervura, o peso com o calculado."""
    calculado = volume_do_vazio(forma)
    return forma.volume_vazio if calculado and 0.0 < forma.volume_vazio <= 1.10 * calculado else 0.0


def volume_do_vazio(forma: FormaNervura, medida_x: float = 0.0, medida_y: float = 0.0) -> float | None:
    """K.3d8a: volume de um vazio da fôrma bidirecional (m³), sólido de bases retangulares (`extensoes_do_vazio`, embaixo
    e em cima), altura da fôrma. Fórmula do
    prismatoide, exata para esse sólido: V = h/6 · (A_inf + 4·A_meio + A_sup), A_meio com as medidas médias. Na
    unidirecional a peça é um prisma de seção trapezoidal com o comprimento do bloco, V = h·L·(b_inf + b_sup)/2
    (VI.11e3e2); sem o comprimento (o vazio é uma faixa contínua), None. Vazio cortado: `medida_x`/`medida_y` são as
    larguras médias que ficam (0 = vazio inteiro); ver `larguras_cortadas`. O sólido continua um prismatoide."""
    if validar_forma(forma) or (forma.tipo != "bidirecional" and not forma.comprimento > 0.0):
        return None
    (xi, xs), (yi, ys) = extensoes_do_vazio(forma, medida_x, medida_y)
    a_meio = (xi + xs) / 2 * (yi + ys) / 2
    return forma.altura / 6 * (xi * yi + 4 * a_meio + xs * ys)


def larguras_cortadas(inferior: float, superior: float, medida: float) -> tuple[float, float]:
    """Larguras embaixo e em cima do vazio cortado por um plano vertical paralelo ao lado (vazio junto de viga): o lado
    que fica mantém a inclinação e o corte é vertical, então ficam inferior/2 + d e superior/2 + d, com d a distância do
    plano ao meio do vazio, achada pela largura média que fica: d = medida − (inferior + superior)/4. Medida 0 ou a
    média inteira: o vazio inteiro."""
    media = (inferior + superior) / 2
    if not 0 < medida < media - 1e-9:
        return inferior, superior
    d = medida - media / 2
    return inferior / 2 + d, superior / 2 + d


def passo_dos_vazios(centros, eixo: int, intereixo: float) -> float:
    """D-2661: o passo (m) entre vazios vizinhos da mesma fileira ao longo do `eixo` da planta (0 = x, 1 = y), quando os
    vazios foram lançados com um passo um pouco diferente do intereixo da fôrma; senão, o `intereixo`.

    OBRA-7 (LDF e FOR0004M.GRE do TQS V26): a fôrma dá 0,61 m (vazio de 48,5 cm embaixo e 43,5 em cima) e os VNERV de 47 cm estão a cada
    0,62 m; as linhas da grelha do TQS correm a 0,62 m. Com 0,61 a malha se afastava 1 cm por nervura do vazio que a
    alinha e, a uns 30 intereixos dele, corria sobre os vazios, que viravam faixas maciças.
    Vale o passo mais comum, com pelo menos metade dos vizinhos (a menos de 1,5 intereixo) nele e até 10 % do
    intereixo de diferença: fora disso a fileira não é a modulação da fôrma."""
    fileiras: dict[int, list[float]] = {}
    for c in centros:
        fileiras.setdefault(round(c[1 - eixo] * 100), []).append(c[eixo])
    passos: Counter = Counter()
    for f in fileiras.values():
        f.sort()
        passos.update(round(b - a, 4) for a, b in pairwise(f) if 1e-3 < b - a < 1.5 * intereixo)
    if not passos:
        return intereixo
    passo, vezes = max(passos.items(), key=lambda x: (x[1], -x[0]))
    if 2 * vezes < passos.total() or not 1e-3 < abs(passo - intereixo) <= 0.1 * intereixo:
        return intereixo
    return passo


def extensoes_do_vazio(forma: FormaNervura, medida_x: float = 0.0, medida_y: float = 0.0) -> tuple[tuple[float, float],
                                                                                                 tuple[float, float]]:
    """Extensões do vazio ao longo dos eixos x e y da fôrma, ((embaixo, em cima) em x, (embaixo, em cima) em y), com o
    corte (`larguras_cortadas`). Convenção única (D-99): `vazio_*_x` é o vazio entre as nervuras que correm em x,
    medido em y; então a extensão em x vem de `vazio_*_y` e a em y de `vazio_*_x`. `medida_x`/`medida_y` (VazioLaje,
    VNERV ESX/ESY) são as larguras médias que ficam ao longo de x e de y. Na unidirecional a extensão em x é a da
    peça: o comprimento do bloco ou a medida cortada (VI.11e3e2; zero no vazio contínuo)."""
    if forma.tipo != "bidirecional":
        x = medida_x or forma.comprimento
        return (x, x), larguras_cortadas(forma.vazio_inferior_x, forma.vazio_superior_x, medida_y)
    return (larguras_cortadas(forma.vazio_inferior_y, forma.vazio_superior_y, medida_x),
            larguras_cortadas(forma.vazio_inferior_x, forma.vazio_superior_x, medida_y))
