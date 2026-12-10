"""VI.4 (ADR-0016): o TQS não aceita pilar nascendo em laje no modelo IV (exige o VI; informação do Eng. Rodrigo,
10/12/2026). Com o edifício no modelo IV, a consistência da planta avisa (C-12, aviso, não erro: o Estructo processa
com a aproximação da IP.2) no pavimento onde o pilar nasce; no modelo VI, nada. Caso: o da `test_pilar_nasce_laje_ip2`
(P3 nasce na laje L1 do Piso 1)."""
from estructo.modelo import consistencia_planta as cp
from tests.test_pilar_nasce_laje_ip2 import _caso


def _c12(ed):
    return [m for m in cp.ocorrencias(ed) if m.codigo == "C-12"]


def test_modelo_iv_avisa_o_pilar_que_nasce_em_laje():
    _proj, ed, piso, _cob, p3 = _caso()
    ed.modelo_estrutural = "IV"
    marc = _c12(ed)
    assert len(marc) == 1
    m = marc[0]
    assert m.severidade == cp.AVISO_C and m.pavimento_id == piso.id and p3.id in m.ids
    assert "P3" in m.mensagem and "modelo VI" in m.mensagem


def test_modelo_vi_nao_avisa():
    _proj, ed, *_ = _caso()
    ed.modelo_estrutural = "VI"
    assert _c12(ed) == []


def test_o_aviso_vai_para_a_central_sem_bloquear():
    from estructo.modelo import AVISO, ERRO, validar
    proj, ed, *_ = _caso()
    ed.modelo_estrutural = "IV"
    probs = [p for p in validar(proj) if p.chave and p.chave.startswith("C-12")]
    assert probs and all(p.severidade == AVISO for p in probs) and not any(p.severidade == ERRO for p in probs)
