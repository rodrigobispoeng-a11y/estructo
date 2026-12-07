"""Pedidos do Eng. Rodrigo (07/12/2026, 12h55–12h59 Cuiabá):
- «a numeração da folha sempre é no início», com o PDF 000-MODELO-NOMENCLATURA DE ARQUIVOS_R00: o código da folha na
  nomenclatura do escritório NUMPLA-AGE-FASE-OBRA-PLANOS-CODELEM-LOCALIZAÇÃO-RREVISÃO;
- A0 estendido A0-EXT1 (898 × 1200 mm), A0-EXT2 (898 × 1400) e A0-EXT3 (898 × 1600), só nas plantas de fôrmas.

Oráculos à mão: obra «Residencial Aurora» → iniciais RA + a letra seguinte E = RAE; planta de fôrmas do pavimento
Fundação = planta de locação (PLA-FUN-LOC, o exemplo 001 do modelo, com o elemento FUN quando o tipo de fundação não é
único); a 2ª folha da lista, vigas do Térreo, executivo, nunca emitida → 002-SCO-PE-RAE-ARM-VIG-TER-R00.
"""
from __future__ import annotations

import pytest

from estructo.desenho import carimbo as cb
from estructo.desenho import emitir as emt
from estructo.desenho import folha as fl
from estructo.modelo import emissao as em
from estructo.modelo.pranchas import CriteriosPranchas, validar_criterios_pranchas


def _projeto():
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from tests.test_elementos_fisicos import _edificio
    projeto = Projeto(obra=Obra("Residencial Aurora", autores=["A"]))
    ed = adicionar_edificio(projeto, _edificio())
    fund = next(p for p in ed.pavimentos if p.tipo == "Fundação")
    ter = next(p for p in ed.pavimentos if p.tipo == "Térreo")
    ed.folhas += [em.Folha("Locação", "Formas", "A1", fund.id), em.Folha("Vigas", "Armação de vigas", "A1", ter.id),
                  em.Folha("Pilares", "Armação de pilares", "A1", "")]
    return projeto, ed


def test_codigo_comeca_pelo_numero_na_nomenclatura_do_escritorio():
    projeto, ed = _projeto()
    codigos = [cb.dados_do_carimbo(projeto, ed, f)["codigo"] for f in ed.folhas]
    # EO.5 (D-1350, escolha do Eng. Rodrigo depois da emissão da OBRA-3): sem sigla de obra nos critérios, o campo sai
    # do código (antes, hipótese da D-1300, as iniciais RAE); a regra das iniciais ficou só como sugestão
    assert codigos == ["001-SCO-PE-PLA-FUN-LOC-R00", "002-SCO-PE-ARM-VIG-TER-R00", "003-SCO-PE-ARM-PIL-GER-R00"]
    assert cb.sigla_automatica_da_obra(ed, projeto) == "RAE"
    ed.fundacao = "Sapatas"
    ed.folhas[1].revisao, ed.folhas[1].status = 2, em.EMITIDA
    projeto.criterios_pranchas = CriteriosPranchas(agente_codigo="STR", obra_codigo="EDF")
    assert cb.dados_do_carimbo(projeto, ed, ed.folhas[0])["codigo"] == "001-STR-PE-EDF-PLA-SAP-LOC-R00"
    assert cb.dados_do_carimbo(projeto, ed, ed.folhas[1])["codigo"] == "002-STR-PE-EDF-ARM-VIG-TER-R02"
    # o arquivo emitido leva o próprio código (já termina na revisão)
    assert emt.nome_do_arquivo(projeto, ed, ed.folhas[1], "pdf") == "002-STR-PE-EDF-ARM-VIG-TER-R02.pdf"


def test_codigos_invalidos_nos_criterios():
    assert validar_criterios_pranchas(CriteriosPranchas(agente_codigo="SC"))
    assert validar_criterios_pranchas(CriteriosPranchas(obra_codigo="AB"))
    assert not validar_criterios_pranchas(CriteriosPranchas(obra_codigo="EDIFICATTO"))


@pytest.mark.parametrize("formato,largura", [("A0-EXT1", 1200.0), ("A0-EXT2", 1400.0), ("A0-EXT3", 1600.0)])
def test_a0_estendido_so_nas_plantas_de_formas(formato, largura):
    folha = em.Folha("Fôrmas", "Formas", formato, "")
    assert not em.validar_folha(folha)
    assert em.validar_folha(em.Folha("Vigas", "Armação de vigas", formato, ""))
    p = fl.papel_da_folha(folha, CriteriosPranchas())
    assert (p.largura, p.altura) == (largura, 898.0)
    assert formato in em.formatos_do_conteudo("Formas") and formato not in em.formatos_do_conteudo("Armação de vigas")
    assert not validar_criterios_pranchas(CriteriosPranchas(formatos_folhas={"Formas": [formato, "A0"]}))
    assert validar_criterios_pranchas(CriteriosPranchas(formatos_folhas={"Armação de vigas": [formato]}))
