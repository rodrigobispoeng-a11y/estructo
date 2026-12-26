"""U.15r3 (M.8b, 28/11/2026): anexo do memorial com a auditoria do processamento. Escreve o que o registro do último
processamento guardou (revisão, data, assinatura de cada grupo, aceite do engenheiro) e os avisos da Central dos
elementos do memorial; não calcula nada.

Conferência à mão, com o caso das sapatas S1 e S2 de `test_fatia_sapata`:
- registro com revisão 3, data 28/11/2026, grupo «sapatas» com assinatura «a1b2c3d4e5f6» e aceite da mesma
  assinatura em 28/11/2026 por «Eng. R.»: a linha das Sapatas diz 2 elementos, a assinatura curta «a1b2c3d4» e
  «aceito em 28/11/2026 (Eng. R.)»;
- com o aceite de outra assinatura: «resultado mudou desde o aceite de 28/11/2026»; sem aceite: «não conferido»;
- a Central com um erro na S2 e um aviso de outro elemento: só o da S2 entra no anexo;
- sem registro: o anexo diz que o memorial saiu do cálculo da sessão, sem processamento global registrado.
"""
from __future__ import annotations

import pytest

from estructo import memoria as me
from estructo.modelo.registro_processamento import RegistroProcessamento


@pytest.fixture(scope="module")
def sapatas():
    from test_fatia_sapata import _caso

    from estructo.aplicacoes import memorias as mm
    from estructo.fundacoes.sapatas import processamento as ps
    proj, ed = _caso()
    proc = ps.processar(proj, ed)
    return proj, ed, mm.memorias_do_grupo(ed, {"sapatas": proc}, "sapatas")


def _registro(ms, conferencia=None):
    from estructo.avisos import Aviso, Central
    c = Central()
    c.por_origem["sapatas"] = [Aviso("SAP-01", "erro", "tensão no solo acima da admissível", ms[1].elemento_id,
                                     "sapatas")]
    c.por_origem["vigas"] = [Aviso("VIG-07", "aviso", "abertura de fissuras", "outro-elemento", "vigas")]
    return RegistroProcessamento(revisao=3, data="28/11/2026", grupos_processados={"sapatas": "a1b2c3d4e5f6"},
                                 conferencias=conferencia or {}, avisos=c.para_dicionario())


def _tabela(secoes, titulo):
    sec = next(s for s in secoes if s.titulo.startswith(titulo))
    return next(b for b in sec.blocos if isinstance(b, me.Tabela))


def test_grupos_com_aceite(sapatas):
    from estructo.aplicacoes import memorias as mm
    _p, _e, ms = sapatas
    reg = _registro(ms, {"sapatas": {"assinatura": "a1b2c3d4e5f6", "data": "28/11/2026", "responsavel": "Eng. R."}})
    secoes = mm.auditoria_do_memorial(reg, ms)
    proc = dict(next(b for b in secoes[0].blocos if isinstance(b, me.ChaveValor)).pares)
    assert proc["Revisão do processamento global"] == "3" and proc["Data"] == "28/11/2026"
    (linha,) = _tabela(secoes, "Conferência dos grupos").linhas
    assert linha == ["Sapatas", "2", ms[0].situacao if ms[0].situacao == ms[1].situacao else me.pior(
        m.situacao for m in ms), "a1b2c3d4", "aceito em 28/11/2026 (Eng. R.)"]


def test_aceite_velho_e_sem_aceite(sapatas):
    from estructo.aplicacoes import memorias as mm
    _p, _e, ms = sapatas
    velho = _registro(ms, {"sapatas": {"assinatura": "outra", "data": "28/11/2026"}})
    assert _tabela(mm.auditoria_do_memorial(velho, ms), "Conferência").linhas[0][-1] == \
        "resultado mudou desde o aceite de 28/11/2026"
    assert _tabela(mm.auditoria_do_memorial(_registro(ms), ms), "Conferência").linhas[0][-1] == "não conferido"


def test_avisos_so_dos_elementos_do_memorial(sapatas):
    from estructo.aplicacoes import memorias as mm
    _p, _e, ms = sapatas
    linhas = _tabela(mm.auditoria_do_memorial(_registro(ms), ms), "Avisos da Central").linhas
    assert linhas == [["erro", "SAP-01", "Sapata S2", "tensão no solo acima da admissível"]]


def test_sem_registro(sapatas):
    from estructo.aplicacoes import memorias as mm
    _p, _e, ms = sapatas
    (sec,) = mm.auditoria_do_memorial(None, ms)
    assert "sem processamento global registrado" in sec.blocos[0].texto


def test_anexo_no_pdf(sapatas, tmp_path):
    from estructo.desenho import emitir
    from tests.test_saida_folha_p7f import _conteudo_pdf
    proj, ed, ms = sapatas
    antes = ed.processamento
    ed.processamento = _registro(ms)
    try:
        from estructo.fundacoes.sapatas import processamento as ps
        caminho = tmp_path / "a.pdf"
        emitir.memorial_do_relatorio(proj, ed, "sapatas", caminho, {"sapatas": ps.processar(proj, ed)})
        texto = _conteudo_pdf(caminho).decode("cp1252", errors="replace")
        assert "Anexo A" in texto and "SAP-01" in texto
    finally:
        ed.processamento = antes
