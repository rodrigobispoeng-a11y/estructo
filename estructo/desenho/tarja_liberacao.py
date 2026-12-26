"""Tarja «PROJETO NÃO LIBERADO PARA EXECUÇÃO!» sobre o carimbo (pedido do Eng. Rodrigo, 25/11/2026). Sem Qt.

Enquanto a fase da folha (`Folha.fase`, escolhida na lista de emissão) não é «Liberado para obra», a folha sai com a
tarja do escritório sobre o carimbo: na tela, no DXF (bloco na camada dos critérios, com as cores do desenho) e no PDF.
O desenho é o bloco «TARJA-NÃO-LIBERADO» do TARJA.dxf enviado pelo Eng. Rodrigo (logotipo e texto, sem os dados da obra
do carimbo de onde veio), em mm, com o canto inferior esquerdo na origem. Decisão do Eng. Rodrigo (cartão de 07/12/2026,
«Sim, para a pasta particular»): o arquivo, com o logotipo do escritório, saiu do repositório (público) e fica na pasta
particular `biblioteca-padrao/` como o template do escritório (`template_escritorio.arquivo_particular`); sem ele, a
folha sai sem a tarja.

Posição: no carimbo do escritório, onde ela está no TARJA.dxf (canto inferior esquerdo a 85,3 × 61,2 mm do canto do
carimbo, 76,5 mm de largura: medidas tiradas do arquivo, 7,5 unidades por mm); no carimbo provisório, no centro dele,
com 45 % da largura.
"""
from __future__ import annotations

NOME_ARQUIVO = "tarja-nao-liberado.dxf"
VARIAVEL = "ESTRUCTO_TARJA_NAO_LIBERADO"
NOME_BLOCO = "TARJA_NAO_LIBERADO"
LARGURA, ALTURA = 76.5, 64.35                 # mm, a caixa do desenho
CANTO_NO_ESCRITORIO = (85.3, 61.2)            # mm, do canto inferior esquerdo do carimbo do escritório
FRACAO_PROVISORIO = 0.45                      # da largura do carimbo provisório


def vai_na_folha(folha, criterios=None) -> bool:
    """A folha sai com a tarja: o critério ligado e a fase antes de «Liberado para obra»."""
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    return bool(c.tarja_nao_liberado) and not getattr(folha, "liberada", True) and arquivo() is not None


def arquivo():
    """O DXF particular da tarja, ou None (o repositório público não o leva)."""
    from estructo.desenho.template_escritorio import arquivo_particular
    return arquivo_particular(NOME_ARQUIVO, VARIAVEL)


def retangulo(papel, criterios=None) -> tuple[float, float, float, float]:
    """(x0, y0, x1, y1) da tarja no papel (mm)."""
    from estructo.modelo.pranchas import CriteriosPranchas
    from estructo.desenho import carimbo as cb
    c = criterios or CriteriosPranchas()
    x0, y0, x1, y1 = papel.carimbo
    if getattr(papel, "faixa", False):               # MET.22e: dentro da altura da faixa, no meio dela
        largura, altura = (y1 - y0) * LARGURA / ALTURA, y1 - y0
        return (x0 + x1 - largura) / 2, y0, (x0 + x1 + largura) / 2, y0 + altura
    if c.modelo_carimbo == "Escritório":
        esc = (x1 - x0) / cb.LARGURA_ESCRITORIO
        a, b = x0 + CANTO_NO_ESCRITORIO[0] * esc, y0 + CANTO_NO_ESCRITORIO[1] * esc
        return a, b, a + LARGURA * esc, b + ALTURA * esc
    largura = (x1 - x0) * FRACAO_PROVISORIO
    altura = largura * ALTURA / LARGURA
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return cx - largura / 2, cy - altura / 2, cx + largura / 2, cy + altura / 2


_CACHE: dict = {}


def desenho():
    """O DXF da tarja (ezdxf), lido de novo só quando o arquivo muda."""
    import ezdxf
    c = arquivo()
    if c is None:
        raise FileNotFoundError(NOME_ARQUIVO)
    chave = (str(c), c.stat().st_mtime_ns)
    if _CACHE.get("chave") != chave:
        _CACHE.clear()
        _CACHE["chave"], _CACHE["dxf"] = chave, ezdxf.readfile(str(c))
    return _CACHE["dxf"]


def inserir_no_dxf(dxf, papel, criterios=None):
    """O bloco da tarja no DXF da folha (criado uma vez) e a inserção dele sobre o carimbo, na camada dos critérios."""
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    if c.camada_nao_liberado not in dxf.layers:
        dxf.layers.add(c.camada_nao_liberado, color=1)
    if NOME_BLOCO not in dxf.blocks:
        bloco = dxf.blocks.new(NOME_BLOCO)
        for e in desenho().modelspace():
            copia = e.copy()
            copia.dxf.layer = c.camada_nao_liberado
            if copia.dxftype() == "TEXT":
                copia.dxf.style = "Standard"
            bloco.add_entity(copia)
    x0, y0, x1, _ = retangulo(papel, c)
    k = (x1 - x0) / LARGURA
    return dxf.modelspace().add_blockref(NOME_BLOCO, (x0, y0), dxfattribs={
        "layer": c.camada_nao_liberado, "xscale": k, "yscale": k})
