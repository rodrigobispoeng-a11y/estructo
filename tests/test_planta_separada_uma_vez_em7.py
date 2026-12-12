"""EM.7 (11/12/2026): a emissão separa a tabela de consumo da planta uma vez (`separar_tabela`) e passa o resultado a
`mesmo_desenho` e `trocar_dxf`; o desenho guardado é conferido pelo texto, sem lê-lo de novo. Oráculo: as mesmas
chamadas sem `separada` (o caminho de antes), na mesma planta sintética do teste da tabela sobre o carimbo."""
from __future__ import annotations

from estructo.desenho import planta_folha as plf
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_planta_corte_na_folha_27_11 import _edificio
from tests.test_tabela_consumo_sobre_carimbo_07_12 import _gerar, _planta_com_tabela


def _assinaturas(dif):
    return sorted((a.id, plf._assinatura(plf.dxf_do_documento(a.depois)), repr([o.primitiva for o in a.depois.objetos]))
                  for a in dif.alterados)


def test_separada_igual_a_separar_de_novo(monkeypatch):
    projeto, ed, pav, hist = _edificio()
    _gerar(ed, hist, pav, CriteriosPranchas())
    planta = next(d for d in ed.documentos if plf.e_planta(d))
    for desloc in (0.0, 500.0):
        nova = _planta_com_tabela(desloc)
        esperado = (plf.mesmo_desenho(planta, nova), _assinaturas(plf.trocar_dxf(ed, planta.id, nova)))
        nova = _planta_com_tabela(desloc)
        chamadas = []
        original = plf.separar_tabela
        monkeypatch.setattr(plf, "separar_tabela", lambda d: chamadas.append(1) or original(d))
        separada = plf.separar_tabela(nova)
        obtido = (plf.mesmo_desenho(planta, nova, separada),
                  _assinaturas(plf.trocar_dxf(ed, planta.id, nova, separada=separada)))
        monkeypatch.setattr(plf, "separar_tabela", original)
        assert obtido == esperado and len(chamadas) == 1
    assert esperado[0] is True and len(esperado[1]) == 2    # só a tabela andou; a troca leva planta e tabela


def test_conferencia_pelo_texto_guardado():
    projeto, ed, pav, hist = _edificio()
    _gerar(ed, hist, pav, CriteriosPranchas())
    planta = next(d for d in ed.documentos if plf.e_planta(d))
    texto = planta.aplicacao["dxf"]
    assert plf._assinatura_do_texto(texto) == plf._assinatura(plf.dxf_do_documento(planta))
    assert plf._sem_regiao_da_tabela(texto) == (plf._regiao_da_tabela(plf.dxf_do_documento(planta)) is None)
    assert plf.mesmo_desenho(planta, _planta_com_tabela())
