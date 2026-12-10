"""BOT.3 (D-1425, Botanique L413 no 06-LAZER): grupo só de barras de laje, sem caminho até um apoio e com menos de 5 cm
de comprimento somado (cunha de laje de 1 cm entre os trechos da viga curva V802), sai da grelha com aviso
K3-LASCA-SOLTA; antes, a grelha inteira era recusada (K3-SEM-APOIO).

Caso: a laje de 4 × 2,5 m do `test_grelha_pavimento._caso`, com uma barra de laje solta acrescentada no meio dela
(dois nós próprios, sem ligação). Oráculo por contagem à mão:
- barra de 0,01 m (< 0,05): sai; a grelha monta, com o aviso, e tem as mesmas barras e nós do caso sem ela;
- barra de 0,10 m (≥ 0,05): fica; segue o erro K3-SEM-APOIO (não é lasca: pode ser laje de verdade sem apoio).
"""
import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import grelha
from test_grelha_pavimento import _caso, _gerar


@pytest.fixture
def com_barra_solta(monkeypatch):
    def armar(comprimento):
        original = grelha._Gerador.ligar_pelas_bordas

        def ligar(self):
            original(self)
            laje = self.pav.lajes[0]
            org = ct.OrigemAnalitica(laje.id, laje.revisao, "barra", None, self.k, 1, "malha_x")
            modelo = next(b for b in self.barras if b.tipo == "grelha_laje")
            a = self.no(1.0, 1.3, org, apoio="teste_a")
            b = self.no(1.0 + comprimento, 1.3, org, apoio="teste_b")
            self.barra("grelha_laje", a, b, modelo.secao_id, modelo.material_id, [org], 1.0)
        monkeypatch.setattr(grelha._Gerador, "ligar_pelas_bordas", ligar)
    return armar


def test_lasca_de_1cm_sai_com_aviso(com_barra_solta):
    proj, ed, cob, _laje = _caso()
    limpa = _gerar(proj, ed, cob)
    com_barra_solta(0.01)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert any(d.codigo == "K3-LASCA-SOLTA" for d in s.diagnosticos)
    assert len(s.barras) == len(limpa.barras) and len(s.nos) == len(limpa.nos)


def test_trecho_de_10cm_solto_continua_erro(com_barra_solta):
    proj, ed, cob, _laje = _caso()
    com_barra_solta(0.10)
    s = _gerar(proj, ed, cob)
    assert "K3-SEM-APOIO" in {d.codigo for d in s.erros}
