"""Sigla do autor na coluna «DES.» das revisões (pedido do Eng. Rodrigo, 20/12/2026: «as 3 letras iniciais do autor
do projeto. No meu caso: ROD»). Oráculo à mão: as três primeiras letras do primeiro nome do primeiro autor."""
from __future__ import annotations

from estructo.desenho import carimbo as cb
from estructo.desenho import folha as fl
from tests.test_carimbo_p7b import emitir
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_carimbo_p7b import _projeto


def test_sigla_do_autor():
    assert cb.sigla_do_autor(["Rodrigo de Almeida Bispo | Eng. Civil CREA 1234/MT"]) == "ROD"
    assert cb.sigla_do_autor(["Eng. Rodrigo Bispo (Eng. Civil CREA 1234/MT)"]) == "ROD"   # título fora
    assert cb.sigla_do_autor(["Ângela Souza"]) == "ANG"                                    # sem acento
    assert cb.sigla_do_autor(["", "Bruno Lima"]) == "BRU"                                  # primeiro autor com nome
    assert cb.sigla_do_autor([]) == ""


def test_des_das_revisoes_com_a_sigla_do_autor():
    projeto, ed, _ = _projeto()
    projeto.obra.autores = ["Rodrigo de Almeida Bispo | Eng. Civil CREA 1234/MT"]
    f = ed.folhas[0]
    emitir(f, "19/12/2026")
    esc = CriteriosPranchas(modelo_carimbo="Escritório")
    d = cb.dados_do_carimbo(projeto, ed, f, esc)
    assert d["desenhista"] == "ROD"
    textos = [e.texto for e in cb.desenhar(fl.papel_da_folha(f, esc), d, esc) if e.tipo == "texto"]
    assert "ROD" in textos
    # o critério «Desenhista» preenchido continua mandando
    esc2 = CriteriosPranchas(modelo_carimbo="Escritório", desenhista="JPS")
    assert cb.dados_do_carimbo(projeto, ed, f, esc2)["desenhista"] == "JPS"
