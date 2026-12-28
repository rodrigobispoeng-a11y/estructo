"""MET.37: na folha da chapa os trechos da cota somam a medida toda, com o meio milímetro escrito. Oráculo: contas à mão nas chapas do galpão de exemplo."""
from estructo.aplicacoes import metalica_desenho as md
from estructo.desenho import cotas_metalica as ctm
from tests.test_macros_metalicas_met20d import _completo


def test_os_trechos_somam_a_chapa():
    """Chapa simples de 145 × 230 com furos a 62,5 e 167,5 mm: 62,5 + 105 + 62,5 = 230 (com números inteiros, 62 + 105 + 62 = 229)."""
    p, e, *_ = _completo()
    doc = next(d for d in md.documentos(e, p.criterios)[0] if d.aplicacao.get("marca") == "TP1")
    textos = [ctm.texto_da_cota(doc, o.anotacao) for o in doc.objetos if o.anotacao is not None]
    assert textos.count("62,5") == 3 and textos.count("105") == 1 and "167,5" in textos          # dois trechos e a acumulada
    assert not {"62", "63", "167", "168"} & set(textos)
