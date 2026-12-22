"""CT.1 (22/12/2026): os catálogos do TQS para as telas: lê uma vez por versão dos arquivos e entrega às janelas de
cargas, de paredes e de vigotas. A leitura é de `estructo/tqs/catalogos.py`; aqui só a pasta do critério e a guarda."""
from __future__ import annotations

from estructo.cargas import alvenarias as alv
from estructo.tqs import catalogos as ct
from estructo_ui.enchimentos_planta import _criterio

_GUARDADO: dict = {}


def pasta(janela) -> str:
    return str(_criterio(janela, "lajes_enchimento_pasta_tqs"))


def _marca(nomes, onde: str) -> tuple:
    """Caminho, data e tamanho dos arquivos: a leitura guardada vale enquanto eles não mudam."""
    saida = []
    for nome in nomes:
        caminho = ct.localizar(nome, onde)
        try:
            s = caminho.stat() if caminho is not None else None
        except OSError:
            s = None
        saida.append((str(caminho), s.st_mtime_ns, s.st_size) if s is not None else None)
    return tuple(saida)


def cargas(janela) -> ct.CatalogoCargas:
    """As tabelas de norma e as cargas por código; as paredes do catálogo entram na lista das janelas de parede."""
    onde = pasta(janela)
    marca = _marca((*ct.TABELAS_DE_CARGAS, ct.CARGAS_POR_CODIGO), onde)
    if _GUARDADO.get("cargas", (None,))[0] != marca:
        _GUARDADO["cargas"] = (marca, ct.cargas(onde))
    lido = _GUARDADO["cargas"][1]
    alv.usar_catalogo((c.codigo, c.descricao, c.permanente) for c in lido.por_codigo
                      if c.tipo == ct.PAREDE and c.permanente > 0 and not c.variavel)
    return lido


def abrir_vigotas(janela) -> None:
    """Ribbon › Lajes › Vigotas e treliças: o catálogo de treliças e o de vigotas metálicas, para consulta."""
    from estructo_ui.janelas.vigotas import JanelaVigotas
    dialogo = JanelaVigotas(ct.vigotas(pasta(janela)), tuple(str(t) for t in _criterio(janela, "lajes_trelicas")), janela)
    janela._dialogo_vigotas = dialogo                    # para os testes e as capturas
    dialogo.exec()
