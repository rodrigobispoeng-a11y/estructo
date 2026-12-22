"""Textos e geometria das cargas desenhadas na planta do modelador (fatia 1 da frente de cargas, 22/11/2026). Sem Qt.

Pelo modelo do TQS que o Eng. Rodrigo enviou em 22/11/2026 (D-462: as duas parcelas na ordem permanente/acidental):
- carga por área na laje: «CD 0.100/0.150 tf/m2» (só uma parcela: «CD 0.300 tf/m2»), 3 casas; a laje carregada fica
  com o preenchimento verde, a sem carga continua cinza;
- carga linear (parede sobre laje, carga na viga): «CL 0.85 tf/m», 2 casas, numa faixa ao longo da linha (na viga, um
  retângulo interno recuado das faces);
- carga pontual: dois círculos concêntricos e uma linha por componente não nula, «FX 1.00 tf», «FY 1.00/2.00 tf»,
  «MX 25.00 tfm», 2 casas.
Os valores aparecem na unidade de apresentação do projeto (tf no perfil TQS), com «²» como «2» e sem o ponto do
momento, como no TQS.
"""
from __future__ import annotations

import math

from estructo import unidades as un
from estructo.modelo.elementos import COMPONENTES_PONTUAL, NATUREZAS_CARGA

GRANDEZAS_PONTUAL = ("forca", "forca", "forca", "momento", "momento")
RAIOS_PONTUAL_MM = (1.2, 2.4)          # círculos concêntricos da carga pontual (mm de papel)
ALTURA_TEXTO_MM = 2.0                  # texto das cargas (mm de papel)
FAIXA_LINEAR_MM = 2.6                  # largura da faixa da carga linear sobre a laje (mm de papel)
RECUO_VIGA = 0.2                       # recuo do retângulo interno da viga, fração da largura em cada face


def unidade(grandeza: str) -> str:
    """A unidade de apresentação no estilo do TQS: «tf/m2», «tfm»."""
    return un.unidade_de_apresentacao(grandeza).replace("²", "2").replace("·", "")


def _numero(valor_interno: float, grandeza: str, casas: int) -> str:
    v = un.de_interna(valor_interno, grandeza, un.unidade_de_apresentacao(grandeza))
    return f"{v + 0.0:.{casas}f}"


def _par(g: float, q: float, grandeza: str, casas: int) -> str:
    """«g/q» com as duas parcelas; só «g» sem acidental; «0.00/q» só com acidental."""
    if q == 0.0:
        return _numero(g, grandeza, casas)
    return f"{_numero(g, grandeza, casas)}/{_numero(q, grandeza, casas)}"


def somas_por_natureza(cargas) -> tuple[float, float]:
    """(permanente, acidental) somadas das `CargaAplicada`/`CargaLinearLaje` (unidade interna)."""
    g = sum(float(c.valor) for c in cargas if c.natureza == NATUREZAS_CARGA[0])
    q = sum(float(c.valor) for c in cargas if c.natureza == NATUREZAS_CARGA[1])
    return g, q


def rotulo_area(cargas) -> str:
    g, q = somas_por_natureza(cargas)
    return f"CD {_par(g, q, 'pressao', 3)} {unidade('pressao')}"


def rotulo_linear(cargas) -> str:
    g, q = somas_por_natureza(cargas)
    if cargas and all(getattr(c, "por_area", False) for c in cargas):
        # D-1017: carga por área sobre a viga (viga faixa), «CD g/q tf/m2» como a da laje
        return f"CD {_par(g, q, 'pressao', 3)} {unidade('pressao')}"
    return f"CL {_par(g, q, 'forca_por_comprimento', 2)} {unidade('forca_por_comprimento')}"


def rotulo_cobertura(carga) -> str:
    """D-464: «CB g/q tf/m2» (3 casas), como a carga por área."""
    return f"CB {_par(float(carga.permanente), float(carga.variavel), 'pressao', 3)} {unidade('pressao')}"


def rotulo_impacto(impacto) -> str:
    """D-465: «IMP Fx/Fy tf» (2 casas), as forças da Tabela 14 já reduzidas pela distância."""
    from estructo.cargas import impacto as imp
    fx, fy = imp.forcas(impacto.protecao, float(impacto.distancia))
    return f"IMP {_numero(fx, 'forca', 2)}/{_numero(fy, 'forca', 2)} {unidade('forca')}"


def linhas_empuxo(carga) -> tuple[str, list[str]]:
    """EMP.1 (D-2274, pedidos do Eng. Rodrigo de 13/12/2026): o nome e o valor empilhado, TOPO na 1ª linha e BASE na
    2ª, as duas alinhadas à esquerda depois do nome: («EMP1», [«TOPO g/q tf/m2», «BASE g/q tf/m2»]), 3 casas."""
    topo = _par(float(carga.g_topo), float(carga.q_topo), "pressao", 3)
    base = _par(float(carga.g_base), float(carga.q_base), "pressao", 3)
    return carga.nome, [f"TOPO {topo} {unidade('pressao')}", f"BASE {base} {unidade('pressao')}"]


def linhas_pontual(carga) -> list[str]:
    """Uma linha por componente com alguma parcela não nula, na ordem FX, FY, FZ, MX, MY."""
    saida = []
    for i, nome in enumerate(COMPONENTES_PONTUAL):
        g, q = float(carga.permanente[i]), float(carga.variavel[i])
        if g == 0.0 and q == 0.0:
            continue
        saida.append(f"{nome} {_par(g, q, GRANDEZAS_PONTUAL[i], 2)} {unidade(GRANDEZAS_PONTUAL[i])}")
    return saida


def angulo_legivel(a, b) -> float:
    """Ângulo (rad) do trecho a → b virado para o texto não ficar de cabeça para baixo: em (−90°, 90°]."""
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    if ang > math.pi / 2 + 1e-9:
        ang -= math.pi
    elif ang <= -math.pi / 2 + 1e-9:
        ang += math.pi
    return ang


def faixa(a, b, meia_largura: float) -> list[tuple[float, float]]:
    """Retângulo de largura 2·`meia_largura` em torno do trecho a → b (vazio com trecho nulo)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    comp = math.hypot(dx, dy)
    if comp <= 1e-12:
        return []
    nx, ny = -dy / comp * meia_largura, dx / comp * meia_largura
    return [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)]


def trecho_mais_longo(pontos) -> tuple[tuple[float, float], tuple[float, float]] | None:
    pares = [(tuple(a), tuple(b)) for a, b in zip(pontos, pontos[1:])]
    return max(pares, key=lambda p: math.dist(*p)) if pares else None


def subpolilinha(pontos, s0: float, s1: float) -> list[tuple[float, float]]:
    """D-467: o pedaço da polilinha entre as abscissas s0 e s1 (m a partir do primeiro ponto)."""
    pts = [tuple(map(float, q)) for q in pontos]
    saida, inicio = [], 0.0
    for a, b in zip(pts, pts[1:]):
        lg = math.dist(a, b)
        fim = inicio + lg
        u0, u1 = max(s0, inicio), min(s1, fim)
        if u1 > u0 and lg > 0.0:
            p0 = (a[0] + (b[0] - a[0]) * (u0 - inicio) / lg, a[1] + (b[1] - a[1]) * (u0 - inicio) / lg)
            p1 = (a[0] + (b[0] - a[0]) * (u1 - inicio) / lg, a[1] + (b[1] - a[1]) * (u1 - inicio) / lg)
            if not saida:
                saida.append(p0)
            saida.append(p1)
        inicio = fim
    return saida


def rotulo_reservatorio(carga) -> tuple[str, str]:
    """D-470: («RS1 1.000 L», «1.00 tf»): o nome com a capacidade e o peso da água (2 casas)."""
    litros = f"{float(carga.capacidade):,.0f}".replace(",", ".")
    return f"{carga.nome} {litros} L", f"{_numero(carga.peso, 'forca', 2)} {unidade('forca')}"
