"""M.8 (28/11/2026): formato final do memorial. Fonte: Liberation Sans embutida (métrica da Arial, SIL OFL 1.1), com as
letras gregas e os sinais do passo a passo na própria fonte (antes, Helvetica sem embutir e Symbol).

Conferência: o PDF traz o programa da fonte (FontFile2) com o nome subconjunto «+LiberationSans»; o ToUnicode da fonte
devolve os caracteres escritos (λ, ≤, ç); a licença vai junto dos arquivos.
"""
from __future__ import annotations

import re

from estructo import memoria as me


def _pdf(tmp_path):
    from estructo.desenho import memorial_pdf as mp
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo import emissao as em
    ed = Edificio("E", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    m = me.Memoria("p1", "Pilar P1", "Pilares", "", [me.Secao("Esbeltez", [me.Paragrafo("λ = 52,0 ≤ λ1; Seção ç")])])
    caminho = tmp_path / "m.pdf"
    mp.gerar_pdf(Projeto(edificios=[ed]), ed, em.Folha("M", em.CONTEUDO_MEMORIAL, "A4"), [m], caminho, mp.COMPLETO)
    return caminho


def test_fonte_embutida_com_os_simbolos(tmp_path):
    from estructo.desenho import memorial_pdf as mp
    from tests.test_saida_folha_p7f import _conteudo_pdf, _mapas_das_fontes
    assert mp.fontes() == ("LiberationSans", "LiberationSans-Bold")
    caminho = _pdf(tmp_path)
    pdf = caminho.read_bytes()
    assert b"/FontFile2" in pdf and re.search(rb"/BaseFont /[A-Z]{6}\+LiberationSans\b", pdf)
    usados = set("".join("".join(m.values()) for m in _mapas_das_fontes(pdf).values()))
    assert {"λ", "≤", "ç"} <= usados
    assert b"Symbol" not in pdf                                  # os símbolos não vão mais para a Symbol
    assert "Seção" in _conteudo_pdf(caminho).decode("cp1252", errors="replace")


def test_licenca_da_fonte_junto_dos_arquivos():
    from estructo.desenho import memorial_pdf as mp
    ofl = (mp.PASTA_FONTES / "OFL.txt").read_text(encoding="utf-8")
    assert "SIL OPEN FONT LICENSE Version 1.1" in ofl and "Reserved Font Name Liberation" in ofl
    assert all((mp.PASTA_FONTES / f).exists() for f in mp._FONTES.values())
