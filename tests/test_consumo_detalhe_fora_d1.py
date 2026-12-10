"""D1 (revisão do código, 10/12/2026): detalhe cujo resumo de aço falha não conta mais 0 kg calado.

Oráculo à mão, com o edifício de `test_quantitativos_planta._edificio` e o Tipo repetido 2 vezes:
- detalhe «V1» (viga, Tipo, multiplicador 1) com resumo de 100 kg em Ø10 → Vigas = 100 × 2 = 200 kg; Ø10 = 200 kg;
- detalhe «V2» (viga, Tipo) cujo resumo de aço levanta KeyError → não soma e aparece em `detalhes_fora` como
  «V2: KeyError: ...»; o total continua 200 kg (antes: os mesmos 200 kg e nenhum aviso);
- as páginas de consumo e do resumo de materiais mostram «Aço de 1 detalhe(s) fora da soma» com o nome V2.
"""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo import consumo as co
from estructo.desenho import relacao_ferros as rf
from tests.test_quantitativos_planta import _edificio


def _caso(monkeypatch):
    e, tipo = _edificio()
    tipo.repeticoes = 2
    e.documentos = [NS(tipo="armadura_viga", pavimento_id=tipo.id, nome="V1", multiplicador=1),
                    NS(tipo="armadura_viga", pavimento_id=tipo.id, nome="V2", multiplicador=1)]

    def resumo(doc, *a, **k):
        if doc.nome == "V2":
            raise KeyError("aco")
        return NS(total_por_aco={"CA-50": 100.0}, linhas=[NS(bitola="10", peso_kgf=100.0)])
    monkeypatch.setattr(rf, "resumo", resumo)
    return e


def test_detalhe_que_falha_fica_listado_e_nao_soma(monkeypatch):
    c = co.consumo_do_edificio(_caso(monkeypatch))
    assert c.aco_por_grupo == {"Vigas": pytest.approx(200.0)}
    assert c.aco_por_bitola == {"10": pytest.approx(200.0)}
    assert len(c.detalhes_fora) == 1 and c.detalhes_fora[0].startswith("V2: KeyError")


def test_sem_falha_a_lista_fica_vazia(monkeypatch):
    e = _caso(monkeypatch)
    e.documentos = e.documentos[:1]
    c = co.consumo_do_edificio(e)
    assert c.detalhes_fora == [] and c.aco == pytest.approx(200.0)


def test_paginas_mostram_o_detalhe_fora(monkeypatch):
    from estructo import relatorios_resultados as rr
    e = _caso(monkeypatch)
    html = rr._consumo_html(e)
    assert "Aço de 1 detalhe(s) fora da soma" in html and "V2: KeyError" in html
    assert rr.aviso_detalhes_fora(NS(detalhes_fora=[])) == ""


def test_por_peca_nao_cai_com_o_detalhe_que_falha(monkeypatch):
    linhas = co.consumo_por_elemento(_caso(monkeypatch))
    v1 = [el for el in linhas if el.nome == "V1" and el.aco > 0]
    assert v1 and v1[0].aco == pytest.approx(200.0)
