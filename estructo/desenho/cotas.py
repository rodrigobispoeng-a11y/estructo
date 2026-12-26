"""Cotas da planta (pedidos do Eng. Rodrigo, 11/11/2026 00h28 a 00h32). Sem Qt.

Tipos: linear (horizontal ou vertical), alinhada (inclinada), angular, comprimento de arco, raio e diâmetro; a cota
contínua é um modo de lançar lineares encadeadas. A cota é um `DesenhoPlanta` do pavimento: `pontos` são os pontos
medidos e, por último, a posição da linha de cota (ou do texto).

Cota paramétrica: cada ponto medido pode estar amarrado a um vértice de pilar ou de viga (`ancoras`, uma por ponto,
"" = solto). A posição é recalculada do modelo a cada desenho: se o pilar muda de seção ou é movido, a cota acompanha.
Âncora que não acha mais o elemento (apagado, vértice que deixou de existir) usa o ponto gravado e a cota fica marcada
como perdida (desenhada em vermelho).

Tamanhos em mm de papel (estilo de cota do projeto, em `EstiloPlanta`): texto e símbolos seguem a escala da vista,
como os títulos. A geometria é devolvida em metros do modelo; quem desenha só converte para a tela.
"""
from __future__ import annotations

import functools
import math
from dataclasses import dataclass, field
from typing import Callable, Sequence

from estructo.desenho.estilos_cota import FORMA as _FORMA

Ponto = tuple[float, float]

TIPOS_COTA = ("Cota linear", "Cota alinhada", "Cota angular", "Cota de arco", "Cota de raio", "Cota de diâmetro")
# pontos gravados: os medidos e a posição da linha de cota
PONTOS_COTA = {"Cota linear": 3, "Cota alinhada": 3, "Cota angular": 4, "Cota de arco": 4, "Cota de raio": 2,
               "Cota de diâmetro": 2}
# quantos dos pontos são medidos (os que podem ter âncora); o resto é posição
MEDIDOS_COTA = {"Cota linear": 2, "Cota alinhada": 2, "Cota angular": 3, "Cota de arco": 3, "Cota de raio": 2,
                "Cota de diâmetro": 2}
SIMBOLOS_COTA = ("Tick arquitetônico", "Oblíquo", "Seta cheia", "Seta vazada", "Seta aberta", "Ponto", "Ponto vazado",
                 "Nenhum", "Seta alongada")
# pedido do Eng. Rodrigo (21/11/2026): estilo próprio da cota acumulada dos eixos. Uma linha só; cada cota mede do eixo
# de origem até um eixo; seta alongada só na ponta do eixo medido; texto à direita da seta
MODOS_COTA = ("", "acumulada", "metalica")          # MET.30: «metalica» = em mm da peça, no traço das cotas de fabricação (`cotas_metalica`)
SIMBOLO_ACUMULADA = "Seta alongada"
UNIDADES_COTA = {"cm": 100.0, "m": 1.0, "mm": 1000.0}
SIMBOLO_ARCO = ("Antes do texto", "Acima do texto", "Nenhum")
PREFIXO_COTA = "CT"
# G.17: pontos dos lados das faixas das vigas (vigas internas): 1/3, 2/3 e de 10 % em 10 % de 1/20 a 19/20
FRACOES_LADO = (1 / 3, 2 / 3, *(i / 20 for i in range(1, 20)))
TOL_ANCORA = 1e-3          # m: ponto clicado a menos de 1 mm de um vértice amarra a cota nele


@dataclass(frozen=True)
class ParametrosCota:
    """O que a geometria precisa do estilo (mm de papel). Os valores de fábrica são os do estilo de cota da planta de
    fôrmas (`estilos_cota.FORMA`, ponto único dos estilos de cota, 06/12/2026); os detalhes usam `estilos_cota.DETALHE`
    (`estilos_cota.parametros`)."""
    simbolo: str = _FORMA.simbolo
    simbolo_mm: float = _FORMA.simbolo_mm
    afastamento_texto_mm: float = _FORMA.afastamento_texto_mm      # 1 mm do texto à linha (23/11/2026; antes 0,8)
    extensao_mm: float = _FORMA.extensao_mm
    afastamento_origem_mm: float = _FORMA.afastamento_origem_mm
    unidade: str = _FORMA.unidade
    precisao: int = _FORMA.precisao
    precisao_angular: int = 0
    simbolo_arco: str = "Antes do texto"
    texto_mm: float = _FORMA.texto_mm          # J.15g4: altura das maiúsculas do texto (para saber se ele cabe na cota)
    alem_mm: float = _FORMA.alem_mm            # a linha de cota passa das chamadas (detalhes: 1,8 mm, 06/12/2026)
    texto_por_fora: bool = _FORMA.texto_por_fora   # o texto do lado da linha longe do objeto (detalhes, 06/12/2026)
    romans: bool = False                       # largura do texto medida na Romans (lição 42 do HANDOFF)
    casa_se_fracionaria: bool = _FORMA.casa_se_fracionaria   # 158,5 e 19 (Eng. Rodrigo, 06/12/2026)

    @classmethod
    def do_estilo(cls, estilo) -> "ParametrosCota":
        return cls(estilo.cota_simbolo, estilo.cota_simbolo_mm, estilo.cota_afastamento_texto_mm,
                   estilo.cota_extensao_mm, estilo.cota_afastamento_origem_mm, estilo.cota_unidade,
                   int(estilo.cota_precisao), int(estilo.cota_precisao_angular), estilo.cota_simbolo_arco,
                   float(estilo.cota_texto_mm),
                   casa_se_fracionaria=bool(getattr(estilo, "cota_casa_se_fracionaria", False)))


@dataclass
class GeometriaCota:
    valor: float                                   # m (linear, raio, diâmetro, arco) ou graus (angular)
    texto: str
    ponto_texto: Ponto                             # centro de baixo do texto (o texto fica "em cima" da linha)
    angulo_texto: float                            # graus, de −90 a 90 (sempre legível)
    linhas: list[tuple[Ponto, Ponto]] = field(default_factory=list)   # linha de cota e linhas de chamada
    arcos: list[tuple[Ponto, float, float, float]] = field(default_factory=list)   # centro, raio, início e varredura
    #                                                                               (graus, anti-horário)
    simbolos: list[tuple[Ponto, float]] = field(default_factory=list)  # ponta e direção (graus) para onde aponta
    perdida: bool = False
    simbolo: str = ""                              # 21/11/2026: símbolo próprio (cota acumulada); vazio = o do estilo
    texto_fora: bool = False                       # J.15g4: o texto não coube entre as linhas de chamada


# --- números ----------------------------------------------------------------------------
def numero(valor: float, casas: int) -> str:
    """Vírgula decimal (NBR 10126); zero negativo vira zero. Meio arredonda para cima (158,5 → 159 sem casas; o
    `format` do Python arredondava para o par, 158), depois de limpar o ruído da conta em ponto flutuante."""
    from decimal import ROUND_HALF_UP, Decimal
    casas = max(int(casas), 0)
    texto = f"{Decimal(repr(round(float(valor), 9))).quantize(Decimal(1).scaleb(-casas), ROUND_HALF_UP):f}"
    if float(texto) == 0.0:
        texto = texto.lstrip("-")
    return texto.replace(".", ",")


FRACAO_MINIMA = 0.05   # da última casa: abaixo disso (ruído, 380,02) a medida conta como cheia


def casas_da_medida(medida: float, precisao: int, casa_se_fracionaria: bool) -> int:
    """As casas com que a medida (já na unidade da cota) é escrita: a precisão; com `casa_se_fracionaria`, uma a mais
    quando a medida não cabe nela (158,5 cm com precisão 0 → 1 casa; 19 → 0), como a fôrma do TQS (Eng. Rodrigo,
    06/12/2026)."""
    precisao = max(int(precisao), 0)
    if not casa_se_fracionaria:
        return precisao
    v = abs(medida) * 10 ** precisao
    return precisao + 1 if abs(v - round(v)) >= FRACAO_MINIMA else precisao


def formatar(tipo: str, valor: float, par: ParametrosCota) -> str:
    if tipo == "Cota angular":
        return f"{numero(valor, par.precisao_angular)}°"
    v = valor * UNIDADES_COTA.get(par.unidade, 100.0)
    # a casa a mais só nas medidas retas (cota linear e alinhada), as da fôrma do TQS; arco, raio e diâmetro seguem
    # a precisão
    fracao = par.casa_se_fracionaria and tipo in ("Cota linear", "Cota alinhada")
    medida = numero(v, casas_da_medida(v, par.precisao, fracao))
    if tipo == "Cota de raio":
        return f"R{medida}"
    if tipo == "Cota de diâmetro":
        return f"Ø{medida}"
    if tipo == "Cota de arco" and par.simbolo_arco == "Antes do texto":
        return f"⌒{medida}"
    return medida


# --- vetores ----------------------------------------------------------------------------
def _sub(a: Ponto, b: Ponto) -> Ponto:
    return (a[0] - b[0], a[1] - b[1])


def _soma(a: Ponto, b: Ponto, k: float = 1.0) -> Ponto:
    return (a[0] + k * b[0], a[1] + k * b[1])


def _unit(v: Ponto) -> Ponto | None:
    n = math.hypot(*v)
    return None if n <= 1e-12 else (v[0] / n, v[1] / n)


def _legivel(graus: float) -> float:
    """Ângulo do texto entre −90 (exclusive) e 90: nunca de cabeça para baixo."""
    a = (graus + 180.0) % 360.0 - 180.0
    if a > 90.0 + 1e-9:
        a -= 180.0
    elif a <= -90.0 + 1e-9:
        a += 180.0
    return a


def orientacao_linear(p1: Ponto, p2: Ponto, posicao: Ponto) -> str:
    """Regra do AutoCAD: a posição acima ou abaixo do vão dos pontos dá cota horizontal; à esquerda ou à direita,
    vertical; nos cantos (fora dos dois vãos) vale a maior das distâncias entre os pontos."""
    xmin, xmax = sorted((p1[0], p2[0]))
    ymin, ymax = sorted((p1[1], p2[1]))
    dentro_x = xmin - 1e-9 <= posicao[0] <= xmax + 1e-9
    dentro_y = ymin - 1e-9 <= posicao[1] <= ymax + 1e-9
    if dentro_x and not dentro_y:
        return "horizontal"
    if dentro_y and not dentro_x:
        return "vertical"
    return "horizontal" if abs(p2[0] - p1[0]) >= abs(p2[1] - p1[1]) else "vertical"


def _cota_acumulada(a: Ponto, b: Ponto, base1: Ponto, base2: Ponto, valor: float, tipo: str, par: ParametrosCota,
                    mm: Callable[[float], float], exibido: str, ponta: Ponto) -> GeometriaCota:
    """Cota acumulada (pedido de 21/11/2026): linha de a a b, linhas de chamada como na linear, seta alongada só em
    `ponta` (a ou b: o eixo medido) apontando para ele e o texto em cima da linha, à direita da ponta (no sentido de
    leitura), começando a um afastamento de texto dela."""
    g = _cota_reta(a, b, base1, base2, valor, tipo, par, mm, exibido)
    outra = a if ponta == b else b
    u = _unit(_sub(ponta, outra)) or (1.0, 0.0)
    graus = math.degrees(math.atan2(u[1], u[0]))
    ang = _legivel(graus)
    leitura = (math.cos(math.radians(ang)), math.sin(math.radians(ang)))
    normal = (-leitura[1], leitura[0])
    conteudo = exibido.replace("<>", g.texto) if exibido else g.texto
    largura = mm(largura_do_texto_mm(conteudo, par.texto_mm))
    centro = _soma(ponta, leitura, mm(par.afastamento_texto_mm) + largura / 2)
    texto_pt = _soma(centro, normal, mm(par.afastamento_texto_mm))
    linhas = [(a, b)]                                   # linha de cota e as de chamada (sem o texto fora da linear)
    for base, pt in ((base1, a), (base2, b)):
        v = _unit(_sub(pt, base))
        if v is not None:
            d = math.dist(base, pt)
            linhas.append((_soma(base, v, min(mm(par.afastamento_origem_mm), d)), _soma(pt, v, mm(par.extensao_mm))))
    return GeometriaCota(valor, g.texto, texto_pt, ang, linhas, [], [(ponta, graus)], simbolo=SIMBOLO_ACUMULADA)


def _cota_reta(a: Ponto, b: Ponto, base1: Ponto, base2: Ponto, valor: float, tipo: str, par: ParametrosCota,
               mm: Callable[[float], float], exibido: str = "", deslocamento: float = 0.0) -> GeometriaCota:
    """Linha de cota de a a b (já na posição) com as linhas de chamada desde base1 e base2 (pontos medidos)."""
    u = _unit(_sub(b, a)) or (1.0, 0.0)
    alem = mm(par.alem_mm) if par.alem_mm else 0.0
    linhas = [(_soma(a, u, -alem), _soma(b, u, alem)) if alem else (a, b)]
    fora_do_objeto = None                              # normal da linha para o lado longe do objeto
    for base, ponta in ((base1, a), (base2, b)):
        v = _unit(_sub(ponta, base))
        if v is None:
            continue
        fora_do_objeto = fora_do_objeto or v
        d = math.dist(base, ponta)
        inicio = _soma(base, v, min(mm(par.afastamento_origem_mm), d))
        linhas.append((inicio, _soma(ponta, v, mm(par.extensao_mm))))
    graus = math.degrees(math.atan2(u[1], u[0]))
    ang = _legivel(graus)
    normal = (-math.sin(math.radians(ang)), math.cos(math.radians(ang)))   # "para cima" do texto
    # 06/12/2026 (estilo de cota dos detalhes, o da seção do pilar): o texto do lado de fora da linha
    embaixo = bool(par.texto_por_fora and fora_do_objeto is not None
                   and fora_do_objeto[0] * normal[0] + fora_do_objeto[1] * normal[1] < 0)
    meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    if deslocamento:                                   # CA.1: texto deslocado ao longo da linha (cotagem automática)
        meio = _soma(meio, u, deslocamento)
    texto = formatar(tipo, valor, par)
    # o que aparece: o texto próprio com "<>" trocado pela medida (revisor J.15g4), senão a medida
    conteudo = exibido.replace("<>", texto) if exibido else texto
    n_linhas = len(conteudo.split("\n"))
    altura_bloco = mm(par.texto_mm) * (1 + 1.6 * (n_linhas - 1))
    texto_pt = _soma(meio, normal, -(mm(par.afastamento_texto_mm) + altura_bloco) if embaixo
                     else mm(par.afastamento_texto_mm))
    simbolos = [(a, graus + 180.0), (b, graus)]
    largura = mm(largura_do_texto_mm(conteudo, par.texto_mm, par.romans))
    fora = largura > math.dist(a, b)
    if fora:
        # J.15g4 (pedido de 11/11/2026 00h07): o texto não cabe entre as linhas de chamada: vai para fora, depois da
        # ponta a (esquerda ou de baixo), embaixo da linha de cota, que se prolonga até o fim dele. Várias linhas: o
        # bloco todo fica embaixo (a tela empilha para cima a 1,6 × a altura a partir de ponto_texto). Com o texto
        # por fora (detalhes), do lado de fora da linha
        recuo = max(mm(par.simbolo_mm), alem) + mm(par.afastamento_texto_mm)
        fim = _soma(a, u, -(recuo + largura))
        linhas.append((a, fim))
        centro = _soma(a, u, -(recuo + largura / 2))
        cima = par.texto_por_fora and not embaixo and fora_do_objeto is not None
        texto_pt = _soma(centro, normal, mm(par.afastamento_texto_mm) if cima
                         else -(mm(par.afastamento_texto_mm) + altura_bloco))
    return GeometriaCota(valor, texto, texto_pt, ang, linhas, [], simbolos, texto_fora=fora)


# J.15g4: largura dos caracteres em Arial, em múltiplos da altura das maiúsculas (avanço da fonte / altura das
# maiúsculas, 0,716 em): algarismos 0,556 em → 0,78; vírgula e ponto 0,278 em → 0,39; espaço 0,39; o resto 0,9
_LARGURA_CARACTER = {**{c: 0.78 for c in "0123456789"}, ",": 0.39, ".": 0.39, " ": 0.39}


def largura_do_texto_mm(texto: str, altura_mm: float, romans: bool = False) -> float:
    """Largura estimada do texto (mm de papel) com maiúsculas de `altura_mm`, para saber se ele cabe na cota; `romans`:
    a largura real na Romans (as cotas dos detalhes)."""
    linhas = texto.split("\n") or [""]
    if romans:
        from estructo.desenho.fonte_romans import largura_do_texto
        return max(largura_do_texto(linha, altura_mm) for linha in linhas)
    return max(sum(_LARGURA_CARACTER.get(c, 0.9) for c in linha) for linha in linhas) * altura_mm


def geometria(tipo: str, pontos: Sequence[Ponto], par: ParametrosCota, mm: Callable[[float], float],
              orientacao: str = "", exibido: str = "", modo: str = "", deslocamento: float = 0.0) -> GeometriaCota | None:
    """Geometria da cota em metros do modelo; `mm(v)` converte mm de papel em metros (escala da vista).
    None quando os pontos não definem a medida (pontos coincidentes, arco por pontos alinhados)."""
    pts = [(float(x), float(y)) for x, y in pontos]
    if len(pts) != PONTOS_COTA.get(tipo, -1):
        return None
    if tipo == "Cota linear":
        p1, p2, pos = pts
        o = orientacao or orientacao_linear(p1, p2, pos)
        if o == "horizontal":
            a, b, valor = (p1[0], pos[1]), (p2[0], pos[1]), abs(p2[0] - p1[0])
        else:
            a, b, valor = (pos[0], p1[1]), (pos[0], p2[1]), abs(p2[1] - p1[1])
        if valor <= 1e-9:
            return None
        ponta = b                                           # cota acumulada: o 2º ponto medido é o eixo
        if (o == "horizontal" and a[0] > b[0]) or (o == "vertical" and a[1] > b[1]):
            a, b, p1, p2 = b, a, p2, p1                     # da esquerda para a direita, de baixo para cima
        if modo == "acumulada":
            return _cota_acumulada(a, b, p1, p2, valor, tipo, par, mm, exibido, ponta)
        return _cota_reta(a, b, p1, p2, valor, tipo, par, mm, exibido, deslocamento)
    if tipo == "Cota alinhada":
        p1, p2, pos = pts
        u = _unit(_sub(p2, p1))
        if u is None:
            return None
        n = (-u[1], u[0])
        d = (pos[0] - p1[0]) * n[0] + (pos[1] - p1[1]) * n[1]
        return _cota_reta(_soma(p1, n, d), _soma(p2, n, d), p1, p2, math.dist(p1, p2), tipo, par, mm, exibido)
    if tipo in ("Cota de raio", "Cota de diâmetro"):
        centro, ponto = pts
        r = math.dist(centro, ponto)
        if r <= 1e-9:
            return None
        u = _unit(_sub(ponto, centro))
        graus = math.degrees(math.atan2(u[1], u[0]))
        if tipo == "Cota de raio":
            a, b, valor, simbolos = centro, ponto, r, [(ponto, graus)]
        else:
            a, b, valor = _soma(centro, u, -r), ponto, 2 * r
            simbolos = [(a, graus + 180.0), (b, graus)]
        ang = _legivel(graus)
        normal = (-math.sin(math.radians(ang)), math.cos(math.radians(ang)))
        meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) if tipo == "Cota de diâmetro" else _soma(centro, u, r / 2)
        return GeometriaCota(valor, formatar(tipo, valor, par), _soma(meio, normal, mm(par.afastamento_texto_mm)),
                             ang, [(a, b)], [], simbolos)
    if tipo == "Cota angular":
        v, p1, p2, pos = pts
        u1, u2 = _unit(_sub(p1, v)), _unit(_sub(p2, v))
        if u1 is None or u2 is None:
            return None
        a1, a2 = math.degrees(math.atan2(u1[1], u1[0])), math.degrees(math.atan2(u2[1], u2[0]))
        varredura = (a2 - a1) % 360.0
        if varredura <= 1e-9:
            return None
        ap = math.degrees(math.atan2(pos[1] - v[1], pos[0] - v[0]))
        medidos = [p1, p2]
        if (ap - a1) % 360.0 > varredura + 1e-9:            # posição do outro lado: o ângulo de p2 a p1 (replemento)
            a1, varredura, medidos = a2, 360.0 - varredura, [p2, p1]
        r = math.dist(v, pos)
        if r <= 1e-9:
            return None
        return _arco_de_cota(v, r, a1, varredura, medidos, varredura, tipo, par, mm)
    if tipo == "Cota de arco":
        ini, meio, fim, pos = pts
        circ = _circulo_por_tres(ini, meio, fim)
        if circ is None:
            return None
        c, raio = circ
        a_ini = math.degrees(math.atan2(ini[1] - c[1], ini[0] - c[0]))
        a_meio = math.degrees(math.atan2(meio[1] - c[1], meio[0] - c[0]))
        a_fim = math.degrees(math.atan2(fim[1] - c[1], fim[0] - c[0]))
        varredura = (a_fim - a_ini) % 360.0
        if (a_meio - a_ini) % 360.0 > varredura:            # o arco passa pelo outro lado: do fim ao início
            a_ini, varredura = a_fim, 360.0 - varredura
            ini, fim = fim, ini
        comprimento = raio * math.radians(varredura)
        r = math.dist(c, pos)
        if r <= 1e-9:
            return None
        return _arco_de_cota(c, r, a_ini, varredura, [ini, fim], comprimento, tipo, par, mm)
    return None


def _arco_de_cota(c: Ponto, r: float, inicio: float, varredura: float, medidos: list[Ponto], valor: float,
                  tipo: str, par: ParametrosCota, mm) -> GeometriaCota:
    """Arco de cota de raio r em c, de `inicio` (graus) por `varredura` anti-horária, com linhas de chamada radiais
    desde os pontos medidos e o texto no meio do arco, por fora."""
    def no_arco(graus):
        t = math.radians(graus)
        return (c[0] + r * math.cos(t), c[1] + r * math.sin(t))
    p_ini, p_fim = no_arco(inicio), no_arco(inicio + varredura)
    linhas = []
    for base, ponta in zip(medidos, (p_ini, p_fim)):
        u = _unit(_sub(ponta, base))
        if u is None:
            continue
        d = math.dist(base, ponta)
        linhas.append((_soma(base, u, min(mm(par.afastamento_origem_mm), d)), _soma(ponta, u, mm(par.extensao_mm))))
    meio_graus = inicio + varredura / 2
    radial = (math.cos(math.radians(meio_graus)), math.sin(math.radians(meio_graus)))
    texto_pt = _soma(no_arco(meio_graus), radial, mm(par.afastamento_texto_mm))
    ang = _legivel(meio_graus - 90.0)
    simbolos = [(p_ini, inicio - 90.0), (p_fim, inicio + varredura + 90.0)]   # tangentes, para fora do arco
    g = GeometriaCota(valor, formatar(tipo, valor, par), texto_pt, ang, linhas, [(c, r, inicio, varredura)], simbolos)
    if tipo == "Cota de arco" and par.simbolo_arco == "Acima do texto":
        g.texto = "⌒\n" + g.texto
    return g


def _circulo_por_tres(a: Ponto, b: Ponto, c: Ponto) -> tuple[Ponto, float] | None:
    d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
    if abs(d) <= 1e-12:
        return None
    a2, b2, c2 = a[0] ** 2 + a[1] ** 2, b[0] ** 2 + b[1] ** 2, c[0] ** 2 + c[1] ** 2
    ux = (a2 * (b[1] - c[1]) + b2 * (c[1] - a[1]) + c2 * (a[1] - b[1])) / d
    uy = (a2 * (c[0] - b[0]) + b2 * (a[0] - c[0]) + c2 * (b[0] - a[0])) / d
    return (ux, uy), math.dist((ux, uy), a)


# --- cota paramétrica --------------------------------------------------------------------
def mapa_de_ancoras(edificio, pavimento, figuras=None) -> dict[str, Ponto]:
    """Pontos de amarração do pavimento: vértices da seção dos pilares que aparecem na planta ("<id>|n<N>v<k>"),
    vértices das faixas das vigas ("<id>|n<N>f<i>v<k>", trecho i) e pontos do eixo das vigas ("<id>|n<N>e<i>"). N é o
    número de vértices do elemento: se ele muda (pilar que vira poligonal, viga com outro número de trechos), a chave
    some e a cota fica perdida, em vez de pular para outro vértice (revisor J.12)."""
    from estructo.modelo import pavimento_tipo as pt
    mapa: dict[str, Ponto] = {}
    if figuras is None:
        from estructo.planta import figuras_da_planta
        figuras = figuras_da_planta(edificio, pavimento.id)
    from estructo.planta import figuras_ativas
    # IU.F124 (16/12/2026): só os pilares do ativo (pelo índice por tipo, sem passar pelas ~3.500 figuras do LAZER da
    # OBRA-7) e os pontos de cada figura de pilar (imutável) guardados pelo objeto
    guardados = _ANCORAS_DOS_PILARES
    for f in figuras_ativas(figuras, ("Pilar",)):
        if f.contornos:
            g = guardados.get(id(f))
            if g is None or g[0] is not f:
                if len(guardados) >= 20_000:
                    guardados.clear()
                g = guardados[id(f)] = (f, _ancoras_do_pilar(f))
            mapa.update(g[1])
    for ab in getattr(pavimento, "aberturas", None) or ():   # G.17b: vértices das aberturas (shafts e furos)
        n = len(ab.contorno)
        for k, q in enumerate(ab.contorno):
            mapa[f"{ab.id}|n{n}a{k}"] = (float(q[0]), float(q[1]))
    for laje in pavimento.lajes:                         # G.17b: vértices dos furos das lajes ("<id>|n<N>h<j>v<k>")
        for j, furo in enumerate(getattr(laje, "furos", None) or ()):
            n = len(furo)
            for k, q in enumerate(furo):
                mapa[f"{laje.id}|n{n}h{j}v{k}"] = (float(q[0]), float(q[1]))
    for viga in pavimento.vigas:
        v = pt.ler(viga, pavimento.id, 1)
        pontos = tuple((float(x), float(y)) for x, y in v.pontos)
        # MS.2 (11/12/2026): os pontos de cada viga guardados pelo valor do que os decide (a conta das faixas de todas
        # as vigas a cada redesenho da planta era a maior parte dos ~30 ms do mapa na OBRA-7)
        try:
            mapa.update(_ancoras_da_viga(viga.id, pontos, v.b, v.alinhamento, v.excentricidade))
        except TypeError:                     # algum valor que não serve de chave: a conta sem guardar
            mapa.update(_ancoras_da_viga.__wrapped__(viga.id, pontos, v.b, v.alinhamento, v.excentricidade))
    # 21/11/2026: pontas dos eixos de locação ("<id>|n2x<k>"): a cotagem dos eixos acompanha o eixo movido
    from estructo.modelo.elementos import eixo_visivel
    for eixo in getattr(edificio, "eixos", None) or ():
        if len(eixo.pontos) == 2 and eixo_visivel(eixo, pavimento.id):
            for k, q in enumerate(eixo.pontos):
                mapa[f"{eixo.id}|n2x{k}"] = (float(q[0]), float(q[1]))
    return mapa


_ANCORAS_DOS_PILARES: dict = {}       # IU.F124: {id da figura: (figura, pontos)}


def _ancoras_do_pilar(f) -> dict:
    from estructo.geometria.poligonos import centroide
    saida: dict = {}
    n = len(f.contornos[0])
    for k, q in enumerate(f.contornos[0]):
        saida[f"{f.elemento_id}|n{n}v{k}"] = (float(q[0]), float(q[1]))
    # G.17a (05/12/2026): o centro da seção, para a cadeia entre os eixos dos pilares
    try:
        c = centroide(f.contornos[0])
    except ValueError:                        # seção sem área (a validação acusa)
        return saida
    saida[f"{f.elemento_id}|n{n}c"] = (float(c[0]), float(c[1]))
    return saida


@functools.lru_cache(maxsize=4096)
def _ancoras_da_viga(ident: str, pontos: tuple, b, alinhamento, excentricidade) -> tuple:
    """(chave, ponto) da viga para `mapa_de_ancoras`, na ordem de sempre: os pontos do eixo, e de cada trecho os
    vértices da faixa, o meio e as frações de cada lado."""
    from estructo.geometria.solidos import faixas_da_polilinha
    saida: dict[str, Ponto] = {}
    n = len(pontos)
    for i, q in enumerate(pontos):
        saida[f"{ident}|n{n}e{i}"] = q
    try:
        faixas = faixas_da_polilinha(list(pontos), b, alinhamento, excentricidade)
    except ValueError:
        return tuple(saida.items())
    for i, faixa in enumerate(faixas):
        for k, q in enumerate(faixa):
            saida[f"{ident}|n{n}f{i}v{k}"] = (float(q[0]), float(q[1]))
        # G.17 (05/12/2026, vigas internas): meio de cada lado da faixa ("<id>|n<N>f<i>m<k>", lado k → k+1)
        # e os pontos em FRACOES_LADO do lado ("...f<i>s<k>_<j>"), onde a cadeia de través da viga
        # interna passa (a cota mede no próprio lado, sem linha de chamada ao longo da face)
        for k, q in enumerate(faixa):
            r = faixa[(k + 1) % len(faixa)]
            saida[f"{ident}|n{n}f{i}m{k}"] = ((float(q[0]) + float(r[0])) / 2, (float(q[1]) + float(r[1])) / 2)
            for j, t in enumerate(FRACOES_LADO, start=1):
                saida[f"{ident}|n{n}f{i}s{k}_{j}"] = (float(q[0]) + t * (float(r[0]) - float(q[0])),
                                                      float(q[1]) + t * (float(r[1]) - float(q[1])))
    return tuple(saida.items())


def ancora_no_ponto(mapa: dict[str, Ponto], ponto: Ponto, tol: float = TOL_ANCORA) -> str:
    """Âncora do vértice no ponto (o mais perto, a menos de `tol`); pilar antes de viga, face antes de eixo."""
    melhor, chave_melhor = None, ""
    for chave, q in mapa.items():
        d = math.dist(q, ponto)
        if d > tol:
            continue
        vertice = chave.split("|", 1)[1]
        prioridade = (1 if "f" in vertice else 2 if "e" in vertice else 0, d)
        if melhor is None or prioridade < melhor:
            melhor, chave_melhor = prioridade, chave
    return chave_melhor


def pontos_da_cota(desenho, mapa: dict[str, Ponto]) -> tuple[list[Ponto], bool]:
    """Pontos atuais da cota: os amarrados vêm do modelo; os soltos e os de âncora perdida, do arquivo.
    Devolve (pontos, perdida)."""
    pontos = [(float(x), float(y)) for x, y in desenho.pontos]
    perdida = False
    for i, chave in enumerate(getattr(desenho, "ancoras", None) or []):
        if not chave or i >= len(pontos):
            continue
        q = mapa.get(chave)
        if q is None:
            perdida = True
        else:
            pontos[i] = q
    return pontos, perdida


def elementos_amarrados(desenho) -> set[str]:
    return {c.split("|", 1)[0] for c in (getattr(desenho, "ancoras", None) or []) if c}


# --- J.15g1: cadeado ao lado do texto (pedido de 11/11/2026 01h56) -------------------------------------------------
# Fechado = cota paramétrica (algum ponto medido amarrado a um vértice); aberto = cota comum, que não acompanha os
# elementos. Medidas em mm de papel, com a origem no canto inferior esquerdo do corpo.
CADEADO_MM = {"largura": 1.6, "altura": 1.2, "raio_alca": 0.5, "perna": 0.35, "folga": 0.6, "abertura": 0.5}


def cota_parametrica(desenho) -> bool:
    return any(getattr(desenho, "ancoras", None) or [])


def cadeado(fechado: bool) -> tuple[tuple[Ponto, Ponto, Ponto, Ponto], list[list[Ponto]]]:
    """(corpo, alça) do cadeado em mm de papel: o corpo é o retângulo largura × altura com o canto inferior esquerdo
    na origem; a alça é uma polilinha em U invertido de raio `raio_alca` centrada no corpo, com as pernas de
    `perna` acima do topo. Aberto: a alça sobe `abertura` e a perna direita fica solta (não toca o corpo)."""
    c = CADEADO_MM
    w, h, r, perna = c["largura"], c["altura"], c["raio_alca"], c["perna"]
    corpo = ((0.0, 0.0), (w, 0.0), (w, h), (0.0, h))
    sobe = 0.0 if fechado else c["abertura"]
    cx, base = w / 2, h + perna + sobe
    arco = [(cx + r * math.cos(math.pi * k / 12), base + r * math.sin(math.pi * k / 12)) for k in range(13)]
    # perna direita (do pé ao arco), o arco (de 0 a π) e a perna esquerda até o corpo; aberto, o pé direito fica a
    # `abertura` acima do corpo (solto)
    return corpo, [[(cx + r, h + sobe)] + arco + [(cx - r, h)]]


# --- cota contínua a partir da última cota (pedido do Eng. Rodrigo, 13/12/2026) -------------------------------------
# «A cota contínua deve dar sequência à última cota feita e não ser uma ferramenta extra: ao fazer uma cota linear e
# então clicar em cota contínua, ela segue a sequência da cota linear pedindo novos pontos.»
def cota_continuavel(d) -> bool:
    """A cota linear comum (três pontos, não acumulada, não automática) que a cota contínua pode continuar."""
    return (getattr(d, "tipo", "") == "Cota linear" and len(getattr(d, "pontos", ()) or ()) == 3
            and not getattr(d, "modo_cota", "") and not str(getattr(d, "cadeia", "") or "").startswith("auto|"))


def ultima_cota_continuavel(desenhos, preferida: str = ""):
    """A cota de onde a contínua segue: a `preferida` (a última feita nesta sessão), se ainda existe e serve; senão a
    última cota linear da lista (a mais nova). None: a contínua começa do zero (três cliques)."""
    desenhos = list(desenhos)
    if preferida:
        d = next((x for x in desenhos if getattr(x, "id", "") == preferida), None)
        if d is not None and cota_continuavel(d):
            return d
    return next((x for x in reversed(desenhos) if cota_continuavel(x)), None)


def sequencia_da_cota(d) -> tuple[Ponto, Ponto, str]:
    """(último ponto medido, posição da linha, orientação) para o próximo elo: o 2º ponto da cota, a mesma linha."""
    p1, p2, pos = (tuple(map(float, q)) for q in d.pontos)
    return p2, pos, (getattr(d, "orientacao", "") or orientacao_linear(p1, p2, pos))
