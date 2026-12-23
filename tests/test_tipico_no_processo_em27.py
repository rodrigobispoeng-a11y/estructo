"""EM.27 (23/12/2026): o detalhe típico gravado num processo de trabalho da emissão sai com a camada, a cor e o tipo de
linha da legenda do escritório, como o que o processo principal grava. A biblioteca é da janela (variável de módulo), que
o processo não herda no Windows: no notebook, duas linhas da folha 013 saíam contínuas quando a folha ia a um processo.

Oráculo: a legenda da biblioteca (nível 175, EIXO, ESTILO_TQS_0003, cor 3) e a emissão com um processo.
"""
from __future__ import annotations

import ezdxf
import pytest

from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import documento as dd
from estructo.desenho import emitir as emt
from estructo.desenho import folha as fl
from estructo.desenho import importar_dxf_detalhe as imp
from estructo.modelo import comandos as cm
from tests.test_padrao_tipicos import _dxf
from tests.test_processos_prontos_em26 import _emitir, _iguais, _obra, em_spawn  # noqa: F401

LEGENDA = {"175": {"camada": "EIXO", "cor": 3, "tipo_linha": "ESTILO_TQS_0003"}}


@pytest.mark.parametrize("com_prontos", [False, True])
def test_tipico_no_processo_sai_com_a_legenda(tmp_path, em_spawn, com_prontos):  # noqa: F811
    desenho = _dxf()
    desenho.layers.add("175")
    desenho.modelspace().add_line((0, 0), (40, 0), dxfattribs={"layer": "175"})
    det, _rel = imp.importar(desenho, "Teste", "Gerais", escala=50, unidade="cm", padrao_forma=True)
    caminho = tmp_path / ("b" + dt.EXTENSAO)
    dt.gravar(dt.BibliotecaDetalhes(detalhes=[det], camadas=LEGENDA), caminho)
    projeto, e = _obra()
    folha = e.folhas[1]
    doc = dd.de_detalhe(det)
    cm.aplicar(e, fl.documento_no_projeto(e, doc))
    cm.aplicar(e, fl.inserir_vista(e, folha.id, doc.id, criterios=projeto.criterios_pranchas))
    dt.definir_biblioteca_do_escritorio(caminho)
    prontos = None
    try:
        um = _emitir(projeto, e, tmp_path / "um", 1)
        prontos = emt.processos_prontos(e, 2) if com_prontos else None
        dois = _emitir(projeto, e, tmp_path / "dois", 2, prontos)
    finally:
        dt.definir_biblioteca_do_escritorio(None)
        if prontos is not None:
            prontos.fechar()
    linhas = [x for a in dois.arquivos if a.endswith(".dxf") and open(a, "rb").read(1)
              for b in ezdxf.readfile(a).blocks for x in b if x.dxf.get("linetype", "") == "ESTILO_TQS_0003"]
    assert linhas
    _iguais(um, dois)
