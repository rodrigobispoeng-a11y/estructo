"""P.9c: memorial resumido do edifício. Normas, materiais, durabilidade e combinações saem uma vez para o edifício,
e o memorial termina numa conclusão condicionada às pendências. É o formato provisório da `PADRAO-MEMORIAL-PDF`, até
o modelo do Eng. Rodrigo (D-267).

Oráculos:
- NBR 6118, tabela 7.2, com CAA II e sem controle rigoroso: cobrimento nominal de 25 mm na laje e de 30 mm na
  viga/pilar.
- Edifício dos testes da P.9e: fck de 30 MPa em vigas, lajes, pilares e fundações. A NBR 6118 sai na edição do
  edifício.
- Conclusão: se algum elemento não está ATENDE, ela é condicionada e a pendência cita o elemento. Sem elemento
  algum, também é condicionada. Com tudo ATENDE e nada pendente, a conclusão é simples.
"""
from __future__ import annotations

import re

from estructo import memoria as me
from estructo.aplicacoes import memorias as mm
from estructo.desenho import memorial_pdf as mp
from tests.test_memorial_p9e_p9f import _com_elementos
from tests.test_saida_folha_p7f import _conteudo_pdf


def _tabela(secao, k=0):
    return [b for b in secao.blocos if isinstance(b, me.Tabela)][k]


def test_secoes_gerais_do_edificio():
    projeto, e, _, _ = _com_elementos()
    secoes = mm.secoes_gerais(projeto, e)
    assert [s.titulo for s in secoes] == ["Normas", "Materiais", "Durabilidade e cobrimentos",
                                         "Coeficientes e combinações"]
    normas = [linha[0] for linha in _tabela(secoes[0]).linhas]
    assert e.norma in normas and "NBR 6122:2022" in normas
    assert dict((l[0], l[1]) for l in _tabela(secoes[1]).linhas) == {"Vigas e lajes": "30", "Pilares": "30",
                                                                     "Fundações": "30"}
    cobrimentos = {l[0]: l[1] for l in _tabela(secoes[2]).linhas}
    assert e.caa == "II" and cobrimentos["laje"] == "25" and cobrimentos["viga/pilar"] == "30"
    assert not any("DUVIDAS" in l[2] for l in _tabela(secoes[2]).linhas)        # sem referência interna no texto


def test_conclusao_condicionada_e_simples():
    def _mem(nome, situacao):
        v = me.Verificacao("Tensão no solo", 1.0, 2.0, "kPa", "NBR 6122:2022", situacao)
        return me.Memoria(nome, nome, "Fundações", secoes=[me.Secao("Verificações", [v])])

    a = _mem("S1", me.ATENDE)
    b = _mem("S2", me.NAO_ATENDE)
    rotulo, _, pend = mm.conclusao([a, b])
    assert rotulo == "Conclusão condicionada." and any(p.startswith("S2:") for p in pend)
    assert mm.conclusao([])[0] == "Conclusão condicionada."
    assert mm.conclusao([a]) == ("Conclusão.", "Todos os elementos do memorial atendem às verificações calculadas.", [])
    assert mm.conclusao([a], ["aviso X"])[2] == ["aviso X"]


def test_pdf_do_memorial_resumido(tmp_path):
    projeto, e, _, _ = _com_elementos()
    folha = next(f for f in e.folhas if f.titulo == "Memorial de cálculo")
    memorias, _ = mm.memorias_do_edificio(e)
    caminho = tmp_path / "memorial.pdf"
    mp.gerar_pdf(projeto, e, folha, memorias, caminho)
    # Sem pdftotext (o CI roda no Windows): o texto sai dos fluxos do reportlab, em WinAnsi com escapes octais.
    conteudo = re.sub(rb"\\([0-7]{3})", lambda m: bytes([int(m.group(1), 8)]), _conteudo_pdf(caminho))
    texto = conteudo.decode("cp1252", errors="replace")
    for trecho in ("Sumário", "Normas", "Materiais", "Durabilidade e cobrimentos", "Coeficientes e combinações",
                   "Conclusão condicionada", "Pendências"):
        assert trecho in texto, trecho
