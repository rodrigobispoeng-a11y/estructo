"""EO.5 (07/12/2026, D-1350): código da folha como na emissão real da OBRA-3 (escolha do Eng. Rodrigo, «Sim, os três»).

Oráculos à mão, pelos códigos da entrega real (009-SCO-PE-FORMAS-TERREO, siglas TER, SUP, HALL, COB, ATC):
- «01-TERREO» → sem a numeração do TQS «TERREO» → TER; «02-SUPERIOR» → SUP; «03-HALL» → HALL (palavra de 4 letras
  fica inteira); «03-COBERTURA» → COB; «04-ATICO» → ATC; «Tipo 2» → TIP2;
- a sigla escrita na lista de pavimentos manda («HAL»);
- sem sigla de obra, a vigas do Superior, 2ª folha, executivo → 002-SCO-PE-ARM-VIG-SUP-R00 (sem «--»).
"""
from __future__ import annotations

from estructo.desenho import carimbo as cb
from estructo.modelo import Edificio, Obra, Pavimento, Projeto, nome_curto, sigla_do_nome, siglas_dos_pavimentos
from estructo.modelo import emissao as em
from estructo.modelo.pranchas import CriteriosPranchas


def _edificio():
    nomes = (("00-TOPO-FUND", "Fundação", 9.5), ("01-TERREO", "Térreo", 10.5), ("02-SUPERIOR", "Tipo", 13.95),
             ("03-HALL", "Tipo", 16.2), ("03-COBERTURA", "Cobertura", 17.2), ("04-ATICO", "Ático", 19.5))
    return Edificio("E", pavimentos=[Pavimento(n, c, 3.0, t) for n, t, c in nomes])


def test_sigla_pelo_nome_sem_a_numeracao_do_tqs():
    assert [sigla_do_nome(n) for n in ("01-TERREO", "02-SUPERIOR", "03-HALL", "03-COBERTURA", "04-ATICO",
                                        "Tipo 2", "Térreo")] == ["TER", "SUP", "HALL", "COB", "ATC", "TIP2", "TER"]
    assert nome_curto("01-TERREO") == "TERREO" and nome_curto("00-TOPO-FUND") == "TOPO-FUND"
    assert nome_curto("Térreo") == "Térreo"


def test_siglas_do_edificio_e_sigla_editada():
    ed = _edificio()
    s = siglas_dos_pavimentos(ed)
    assert [s[p.id] for p in ed.pavimentos[1:]] == ["TER", "SUP", "HALL", "COB", "ATC"]
    ed.pavimentos[3].sigla = "HAL"
    assert siglas_dos_pavimentos(ed)[ed.pavimentos[3].id] == "HAL"


def test_nomes_que_dao_a_mesma_sigla_ficam_com_a_do_tipo():
    ed = Edificio("E", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 3.0, "Tipo"),
                                   Pavimento("Tipo", 6.0, 3.0, "Tipo")])
    s = siglas_dos_pavimentos(ed)
    assert [s[p.id] for p in ed.pavimentos] == ["TER", "01P", "02P"]


def test_codigo_sem_sigla_de_obra_e_com_a_sigla_do_nome():
    ed = _edificio()
    projeto = Projeto(obra=Obra("OBRA-3"), edificios=[ed])
    sup = ed.pavimentos[2]
    ed.folhas += [em.Folha("Perspectivas", "Perspectivas", "A1", ""), em.Folha("Vigas", "Armação de vigas", "A1", sup.id)]
    c = CriteriosPranchas()
    assert cb.codigo_da_folha(ed, ed.folhas[1], c, projeto=projeto) == "002-SCO-PE-ARM-VIG-SUP-R00"
    assert cb.codigo_da_folha(ed, ed.folhas[0], c, projeto=projeto) == "001-SCO-PE-PER-GER-GER-R00"
    c.obra_codigo = "RON"
    assert cb.codigo_da_folha(ed, ed.folhas[1], c, projeto=projeto) == "002-SCO-PE-RON-ARM-VIG-SUP-R00"


def test_sigla_gravada_no_arquivo(tmp_path):
    from estructo.modelo import arquivo as arq
    ed = _edificio()
    ed.pavimentos[3].sigla = "HAL"
    projeto = Projeto(obra=Obra("X"), edificios=[ed])
    lido = arq.abrir(arq.salvar(projeto, tmp_path / "p.estr"))
    assert [p.sigla for p in lido.edificios[0].pavimentos][3] == "HAL"
