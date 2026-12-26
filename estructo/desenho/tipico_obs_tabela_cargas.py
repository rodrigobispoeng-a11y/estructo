"""Detalhe típico «Observações da tabela geral de cargas» (planta de cargas, 13/12/2026). Sem Qt.

Pedido do Eng. Rodrigo (13/12/2026, thread «Reproduzir a planta de cargas do TQS»): as observações da tabela de cargas
com a figura dos eixos «entram como detalhe típico». O quadro segue o da entrega da OBRA-1 (folha 002, «OBSERVAÇÕES
IMPORTANTES»): 1) a legenda de FZ, FY, FX, MX e MY com a figura dos eixos em planta e no espaço; 2) o número de séries
de esforços da tabela, que é o campo paramétrico {SERIES_TABELA_CARGAS} (`tipico_parametrico.CAMPO`), trocado pela
quantidade de séries (caso × componente) da tabela gerada (6 no padrão).

O desenho é feito aqui, no padrão dos típicos da biblioteca (camadas e alturas de texto da planta de fôrmas,
`padrao_tipicos`), e a biblioteca padrão, que fica fora do repositório, o recebe por `tools/tipico_obs_tabela_cargas.py`.
A prancha usa o detalhe da biblioteca (o escritório pode trocar o texto lá), nomeado no critério
`CriteriosPranchas.tipicos_tabela_cargas`.
"""
from __future__ import annotations

import math

from estructo.desenho import detalhes_tipicos as dt

NOME = "FUN-OBS-TABELA-CARGAS"
CATEGORIA = "Fundações"
ESCALA = 50
CAMPO_SERIES = "SERIES_TABELA_CARGAS"
DESCRICAO = ("Desenhado no Estructo (planta de cargas, 13/12/2026): observações da tabela geral de cargas, legenda "
             "de FZ/FX/FY/MX/MY com a figura dos eixos (como a entrega da OBRA-1, folha 002); "
             "{SERIES_TABELA_CARGAS} = séries da tabela.")

MM = ESCALA / 10.0                  # cm do desenho por mm de papel (1:50)
T_TITULO, T_TEXTO = 4.0, 2.4        # mm de papel (`padrao_tipicos`: título 4 mm no 105, dimensão 2,4 mm)
L_TITULO, L_TEXTO, L_SIMBOLO = "TITULOS", "170", "174"
LARGURA = 120.0                     # mm de papel
SETA = 2.0                          # comprimento da ponta das setas (mm)

LEGENDA = ("FZ - CARGA VERTICAL (tf);",
           "FY - CARGA HORIZONTAL NA DIREÇÃO DO EIXO Y (tf);",
           "FX - CARGA HORIZONTAL NA DIREÇÃO DO EIXO X (tf);",
           "MX - MOMENTO EM TORNO DO EIXO X (tf.m);",
           "MY - MOMENTO EM TORNO DO EIXO Y (tf.m);")
NOTA_SERIES = ("2) AS TABELAS POSSUEM {" + CAMPO_SERIES + "} SÉRIES DE ESFORÇOS",
               "(VALORES CARACTERÍSTICOS) MÁXIMOS E MÍNIMOS COM OS SEUS",
               "RESPECTIVOS CONCOMITANTES.")


def _p(x: float, y: float) -> tuple[float, float]:
    """mm de papel → cm do desenho (1:50)."""
    return x * MM, y * MM


def _texto(msp, texto: str, x: float, y: float, altura: float = T_TEXTO, camada: str = L_TEXTO) -> None:
    msp.add_text(texto, height=altura * MM, dxfattribs={"layer": camada, "insert": _p(x, y), "style": "STANDARD"})


def _linha(msp, a, b, camada: str = L_SIMBOLO) -> None:
    msp.add_line(_p(*a), _p(*b), dxfattribs={"layer": camada})


def _ponta(msp, ponta, direcao_graus: float) -> None:
    """Seta aberta em `ponta`, apontando para `direcao_graus`."""
    for d in (150.0, -150.0):
        a = math.radians(direcao_graus + d)
        _linha(msp, ponta, (ponta[0] + SETA * math.cos(a), ponta[1] + SETA * math.sin(a)))


def _seta(msp, a, b, duas: bool = False) -> None:
    _linha(msp, a, b)
    ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    _ponta(msp, b, ang)
    if duas:
        _ponta(msp, a, ang + 180.0)


def _momento(msp, centro, raio: float, ini: float, fim: float) -> None:
    """Seta curva do momento: arco de `ini` a `fim` (graus, anti-horário) com a ponta no fim."""
    msp.add_arc(_p(*centro), raio * MM, ini, fim, dxfattribs={"layer": L_SIMBOLO})
    f = math.radians(fim)
    ponta = (centro[0] + raio * math.cos(f), centro[1] + raio * math.sin(f))
    _ponta(msp, ponta, fim + 90.0)


def desenhar_dxf():
    """O quadro em DXF (cm, 1:50), canto superior esquerdo na origem."""
    import ezdxf
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = 5                    # cm
    msp = doc.modelspace()
    from estructo.desenho.fonte_romans import largura_do_texto
    tit = "OBSERVAÇÕES IMPORTANTES:"
    _texto(msp, tit, 4.0, -9.0, T_TITULO, L_TITULO)
    _linha(msp, (4.0, -10.5), (4.0 + largura_do_texto(tit, T_TITULO), -10.5), L_TEXTO)
    _texto(msp, "1) LEGENDA (VER FIGURA ABAIXO):", 4.0, -17.0)
    for i, t in enumerate(LEGENDA):
        _texto(msp, t, 10.0, -23.0 - 5.0 * i)
    # vista em planta: Y para cima, X para a direita, Z saindo do papel (círculo com ponto)
    o = (32.0, -82.0)
    _seta(msp, (o[0], o[1] + 3.0), (o[0], o[1] + 30.0))
    _seta(msp, (o[0] + 3.0, o[1]), (o[0] + 40.0, o[1]))
    msp.add_circle(_p(*o), 3.0 * MM, dxfattribs={"layer": L_SIMBOLO})
    msp.add_circle(_p(*o), 0.4 * MM, dxfattribs={"layer": L_SIMBOLO})
    _texto(msp, "Y", o[0] - 4.5, o[1] + 28.0)
    _texto(msp, "X", o[0] + 42.0, o[1] - 1.2)
    _texto(msp, "Z", o[0] - 7.0, o[1] - 5.5)
    _seta(msp, (o[0] - 13.0, o[1] + 12.0), (o[0] - 13.0, o[1] + 22.0), duas=True)
    _texto(msp, "FY", o[0] - 22.0, o[1] + 16.0)
    _seta(msp, (o[0] + 12.0, o[1] - 8.0), (o[0] + 24.0, o[1] - 8.0), duas=True)
    _texto(msp, "FX", o[0] + 15.0, o[1] - 14.0)
    _momento(msp, (o[0], o[1] + 16.0), 3.0, 200.0, 340.0)
    _texto(msp, "MY", o[0] + 5.0, o[1] + 15.0)
    _momento(msp, (o[0] + 22.0, o[1]), 3.0, 110.0, 250.0)
    _texto(msp, "MX", o[0] + 24.0, o[1] + 3.0)
    _texto(msp, "(VISTA EM PLANTA)", o[0] - 14.0, -106.0)
    # vista no espaço: Z para cima, X para a direita, Y em diagonal
    s = (90.0, -86.0)
    _seta(msp, s, (s[0], s[1] + 14.0))
    _seta(msp, s, (s[0] + 15.0, s[1]))
    _seta(msp, s, (s[0] + 11.0, s[1] + 11.0))
    _texto(msp, "Z", s[0] - 4.0, s[1] + 12.0)
    _texto(msp, "X", s[0] + 17.0, s[1] - 1.2)
    _texto(msp, "Y", s[0] + 12.5, s[1] + 11.5)
    _texto(msp, "(VISTA NO ESPAÇO)", s[0] - 8.0, -106.0)
    for i, t in enumerate(NOTA_SERIES):
        _texto(msp, t, 4.0, -115.0 - 5.0 * i)
    fundo = -115.0 - 5.0 * (len(NOTA_SERIES) - 1) - 5.0
    msp.add_lwpolyline([_p(0.0, 0.0), _p(LARGURA, 0.0), _p(LARGURA, fundo), _p(0.0, fundo)], close=True,
                       dxfattribs={"layer": L_TEXTO})
    return doc


def detalhe() -> dt.DetalheTipico:
    """O detalhe típico pronto para a biblioteca, lido pela mesma importação dos típicos do escritório."""
    from estructo.desenho import importar_dxf_detalhe as imp
    det, _rel = imp.importar(desenhar_dxf(), NOME, CATEGORIA, escala=ESCALA, unidade="cm", no_canto=True,
                             padrao_forma=True, chamadas=False)
    det.descricao = DESCRICAO
    erros = dt.validar_detalhe(det)
    if erros:
        raise ValueError("; ".join(erros))
    return det
