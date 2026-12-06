"""Estilos de cota do Estructo (pedido do Eng. Rodrigo, 06/12/2026: «crie um estilo padrão de cotas, que deve ser
reutilizado em todo o Estructo: um padrão de cotas na planta de fôrmas e um padrão de cotas de detalhes de armadura ou
outros detalhes»). Sem Qt. Ponto único dos dois estilos, como a tabela de ferros (`tabela_aco`) é o da tabela:

- `FORMA`: a cota da planta de fôrmas (modelador, verificação, folha de fôrmas, DXF da planta). São os valores de
  fábrica do estilo de cota do projeto (`EstiloPlanta.cota_*`, editável na janela «Estilo de cota»): tick de 1,5 mm,
  texto de 2 mm a 1 mm da linha, chamada a 1 mm do ponto e passando 1,5 mm da linha.
- `DETALHE`: a cota de todo detalhe (armaduras de pilar, viga, sapata, bloco, muro, escada, cortina, protensão e os
  detalhes desenhados no editor). Modelo escolhido pelo Eng. Rodrigo (06/12/2026, captura da seção do pilar): a cota da
  seção dos pilares (`pilar_detalhe._Det.cota`, modelo DET-PILARES do escritório): linha contínua, tique a 45° de
  1,5 mm, chamada começando a 2 mm do objeto e passando 1,8 mm da linha, linha passando 1,8 mm das chamadas, texto
  Romans de 2 mm no meio, do lado de fora da linha (longe do objeto), verde na tela e 0,20 mm na plotagem (regra de
  05/12/2026 para textos e cotas dos detalhamentos). Única diferença em relação ao pilar: o texto fica a 1 mm da linha
  (regra de 22-23/11/2026, «texto nunca colado na linha»; o pilar tinha 0,6 mm). Hipótese D-1200.

Tamanhos em mm de papel. Dois caminhos de desenho, a mesma regra:
- a cota como objeto (`DesenhoPlanta` «Cota linear/alinhada»): `parametros(estilo)` dá a `cotas.ParametrosCota` da
  geometria (tela e snaps) e `dimstyle(estilo, ...)` o DIMSTYLE do DXF;
- a cota em traços soltos (os detalhes que desenham linha por linha, como o modelo do escritório): `em_tracos(...)`
  devolve as linhas (cota, chamadas e tiques) e o texto, para o desenhador gravar nos níveis dele.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Callable

Ponto = tuple[float, float]

# nível dos detalhes desenhados em traços soltos (viga): o nome decide a cor da tela (verde, `cores_tela`) e a camada
# do escritório (textos, TEXTARM)
NIVEL_COTAS, NOME_NIVEL_COTAS = 252, "Cotas do detalhe"
FOLGA_CABER_MM = 0.8             # o texto cabe entre as chamadas com isto de folga (seção do pilar: 0,08 cm de papel)


@dataclass(frozen=True)
class EstiloCota:
    """Um estilo de cota, em mm de papel."""
    nome: str
    simbolo: str                     # `cotas.SIMBOLOS_COTA`
    simbolo_mm: float                # tamanho do tique (comprimento do traço a 45°)
    texto_mm: float                  # altura das maiúsculas
    afastamento_texto_mm: float      # do texto à linha de cota
    extensao_mm: float               # a linha de chamada passa da linha de cota
    afastamento_origem_mm: float     # folga entre o ponto medido e a linha de chamada
    alem_mm: float                   # a linha de cota passa das linhas de chamada
    afastamento_linha_mm: float      # posição usual da linha de cota a partir do objeto
    texto_por_fora: bool             # o texto do lado da linha longe do objeto (False: em cima, no sentido de leitura)
    unidade: str = "cm"
    precisao: int = 0
    fonte: str = "Romans"
    espessura_mm: float = 0.20       # traço impresso das linhas e do texto
    tracejada: bool = False
    # Eng. Rodrigo, 06/12/2026 (cartão «Uma casa só quando houver»): a medida que não cabe nas casas da precisão ganha
    # uma casa a mais (158,5 e 19, como a fôrma do TQS); False = sempre a precisão
    casa_se_fracionaria: bool = False


FORMA = EstiloCota("Planta de fôrmas", "Tick arquitetônico", simbolo_mm=1.5, texto_mm=2.0, afastamento_texto_mm=1.0,
                   extensao_mm=1.5, afastamento_origem_mm=1.0, alem_mm=0.0, afastamento_linha_mm=12.0,
                   texto_por_fora=False, espessura_mm=0.18, casa_se_fracionaria=True)
# a cota da seção do pilar (`pilar_detalhe`: COTA_AFAST 0,3, COTA_GAP 0,2, COTA_ALEM 0,18, TIQUE 0,15 cm de papel)
DETALHE = EstiloCota("Detalhes", "Oblíquo", simbolo_mm=1.5, texto_mm=2.0, afastamento_texto_mm=1.0,
                     extensao_mm=1.8, afastamento_origem_mm=2.0, alem_mm=1.8, afastamento_linha_mm=3.0,
                     texto_por_fora=True, espessura_mm=0.20)
ESTILOS = {"forma": FORMA, "detalhe": DETALHE}


def parametros(estilo: EstiloCota = DETALHE):
    """A `cotas.ParametrosCota` do estilo (geometria da cota como objeto)."""
    from estructo.desenho import cotas as ct
    return ct.ParametrosCota(estilo.simbolo, estilo.simbolo_mm, estilo.afastamento_texto_mm, estilo.extensao_mm,
                             estilo.afastamento_origem_mm, estilo.unidade, estilo.precisao, 0, "Antes do texto",
                             estilo.texto_mm, alem_mm=estilo.alem_mm, texto_por_fora=estilo.texto_por_fora,
                             romans=estilo.fonte == "Romans", casa_se_fracionaria=estilo.casa_se_fracionaria)


def estilo_planta(estilo: EstiloCota = DETALHE, base=None):
    """Um `EstiloPlanta` com os campos de cota do estilo (a vista dos documentos desenha as cotas por ele)."""
    from estructo.estilo_planta import EstiloPlanta
    return replace(base if base is not None else EstiloPlanta(), cota_texto_mm=estilo.texto_mm,
                   cota_fonte=estilo.fonte, cota_espessura_mm=estilo.espessura_mm, cota_simbolo=estilo.simbolo,
                   cota_simbolo_mm=estilo.simbolo_mm, cota_afastamento_texto_mm=estilo.afastamento_texto_mm,
                   cota_extensao_mm=estilo.extensao_mm, cota_afastamento_origem_mm=estilo.afastamento_origem_mm,
                   cota_unidade=estilo.unidade, cota_precisao=estilo.precisao,
                   cota_casa_se_fracionaria=estilo.casa_se_fracionaria)


# --------------------------------------------------------------------------------------------------- DXF
# símbolo da cota (`cotas.SIMBOLOS_COTA`) → bloco de seta do DXF (DIMBLK; "" = seta cheia; P.7l2)
BLOCO_DXF = {"Tick arquitetônico": "ARCHTICK", "Oblíquo": "OBLIQUE", "Seta cheia": "", "Seta vazada": "CLOSEDBLANK",
             "Seta aberta": "OPEN", "Ponto": "DOT", "Ponto vazado": "DOTBLANK", "Nenhum": "NONE"}


def dimstyle(estilo: EstiloCota, papel: float, texto_mm: float | None = None, abaixo: bool = False) -> dict:
    """Sobreposições do DIMSTYLE (DXF) para o estilo; `papel` = unidades do desenho por mm de papel. `abaixo`: o texto
    vai embaixo da linha (DIMTAD 4), como sai a cota de detalhe com o objeto em cima dela."""
    from estructo.desenho.saida_folha import ESTILO_ROMANS
    sobre = {"dimtxt": (texto_mm or estilo.texto_mm) * papel, "dimasz": estilo.simbolo_mm * papel,
             "dimexo": estilo.afastamento_origem_mm * papel, "dimexe": estilo.extensao_mm * papel,
             "dimdle": estilo.alem_mm * papel, "dimgap": estilo.afastamento_texto_mm * papel,
             "dimtad": 4 if abaixo else 1, "dimdec": estilo.precisao, "dimtxsty": ESTILO_ROMANS}
    blk = BLOCO_DXF.get(estilo.simbolo, "ARCHTICK")
    if blk == "NONE":
        sobre["dimasz"] = 0.0
    elif blk:
        sobre["dimblk"] = blk
    if blk in ("ARCHTICK", "OBLIQUE"):
        # o bloco do tique do DXF ocupa DIMASZ × DIMASZ: o traço a 45° de `simbolo_mm` tem a projeção × √0,5 (com
        # DIMTSZ o ezdxf desenha o dobro)
        sobre["dimasz"] = estilo.simbolo_mm * math.sqrt(0.5) * papel
    return sobre


def texto_abaixo(p1: Ponto, p2: Ponto, pos: Ponto, estilo: EstiloCota = DETALHE,
                 direcao: Ponto | None = None) -> bool:
    """O texto da cota de p1 a p2 com a linha passando por `pos` fica embaixo da linha (no sentido de leitura) quando
    o estilo põe o texto do lado de fora e o objeto (os pontos medidos) está do lado de cima. `direcao`: a da linha de
    cota (cota linear horizontal (1, 0) ou vertical (0, 1)); sem ela, a de p1 a p2 (cota alinhada)."""
    if not estilo.texto_por_fora:
        return False
    ux, uy = direcao if direcao is not None else (p2[0] - p1[0], p2[1] - p1[1])
    n = math.hypot(ux, uy)
    if n <= 1e-12:
        return False
    ux, uy = ux / n, uy / n
    ang = math.degrees(math.atan2(uy, ux))
    if ang <= -90.0 + 1e-9 or ang > 90.0 + 1e-9:          # leitura da esquerda para a direita (ou de baixo para cima)
        ux, uy = -ux, -uy
    cima = (-uy, ux)
    lado = (pos[0] - p1[0]) * cima[0] + (pos[1] - p1[1]) * cima[1]
    return lado < -1e-12


# --------------------------------------------------------------------------------------------------- traços soltos
@dataclass
class CotaEmTracos:
    """A cota em traços soltos: `linhas` (linha de cota primeiro, depois as chamadas e os tiques) e o texto pelo canto
    de baixo à esquerda (`insercao`), com o ângulo em graus e a altura, nas unidades do desenhador."""
    linhas: list
    texto: str
    insercao: Ponto
    angulo: float
    altura: float
    largura: float
    fora: bool = False               # o texto não coube entre as chamadas


def em_tracos(a: Ponto, b: Ponto, lado: Ponto, texto: str, unidade_mm: float, *, estilo: EstiloCota = DETALHE,
              afastamento: float | None = None, origem: float | None = None, fora: str = "b",
              largura: Callable[[str, float], float] | None = None) -> CotaEmTracos:
    """A cota de `a` a `b` (unidades do desenhador; `unidade_mm` = unidades por mm de papel, 0,1 no detalhe em cm de
    papel) com a linha deslocada para `lado` (normal unitária para fora do objeto) de `afastamento` (padrão: o do
    estilo). `origem`: folga da chamada ao ponto (padrão: a do estilo; 0 = sem chamada, a cota sobre a própria linha,
    como a cadeia do furo da viga). Texto no meio, do lado de fora; cota curta: o texto depois da ponta `fora` ("a" ou
    "b"). `largura(texto, altura)`: a do desenhador (padrão: a Romans real)."""
    from estructo.desenho import cotas as ct
    u = unidade_mm
    e = estilo
    afast = e.afastamento_linha_mm * u if afastamento is None else afastamento
    ori = e.afastamento_origem_mm * u if origem is None else origem
    if largura is None:
        from estructo.desenho.fonte_romans import largura_do_texto
        largura = largura_do_texto
    ux, uy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(ux, uy)
    ux, uy = ux / L, uy / L
    nx, ny = lado
    da = (a[0] + nx * afast, a[1] + ny * afast)
    db = (b[0] + nx * afast, b[1] + ny * afast)
    alem, ext = e.alem_mm * u, e.extensao_mm * u
    linhas = [(da[0] - ux * alem, da[1] - uy * alem), (db[0] + ux * alem, db[1] + uy * alem)]
    saida = [tuple(linhas)]
    if afast > 1e-12 and ori < afast:
        fim = afast + ext
        for p in (a, b):
            saida.append(((p[0] + nx * ori, p[1] + ny * ori), (p[0] + nx * fim, p[1] + ny * fim)))
    tq = math.sqrt(0.5) * e.simbolo_mm * u / 2                        # tique a 45° com a linha
    tx, ty = (ux - uy) * tq, (uy + ux) * tq
    for p in (da, db):
        saida.append(((p[0] + tx, p[1] + ty), (p[0] - tx, p[1] - ty)))
    graus = math.degrees(math.atan2(uy, ux))
    if graus <= -90.0 + 1e-9 or graus > 90.0 + 1e-9:
        graus += 180.0
    g = math.radians(graus)
    dx, dy = math.cos(g), math.sin(g)
    up = (-dy, dx)
    h = e.texto_mm * u
    gap = e.afastamento_texto_mm * u
    # o texto do lado de fora: o «para cima» do texto é a normal para fora, ou a base fica do lado de fora
    por_cima = (up[0] * nx + up[1] * ny > 0) if e.texto_por_fora else True
    base = gap if por_cima else gap + h
    sinal = 1.0 if por_cima else -1.0
    w = largura(texto, h)
    meio = ((da[0] + db[0]) / 2, (da[1] + db[1]) / 2)
    curta = w + FOLGA_CABER_MM * u > L
    if curta:
        k = (L / 2 + alem + gap + w / 2) * (-1.0 if fora == "a" else 1.0)
        meio = (meio[0] + ux * k, meio[1] + uy * k)
    ins = (meio[0] - dx * w / 2 + up[0] * sinal * base, meio[1] - dy * w / 2 + up[1] * sinal * base)
    return CotaEmTracos(saida, texto, ins, graus, h, w, curta)
