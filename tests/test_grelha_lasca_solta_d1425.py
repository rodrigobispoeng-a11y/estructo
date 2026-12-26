"""BOT.3 (D-1425, OBRA-7 L413 no 06-LAZER): grupo só de barras de laje, sem caminho até um apoio e com menos de 5 cm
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
from estructo.modelo import elementos as el
from test_grelha_pavimento import _caso, _gerar


@pytest.fixture
def com_barra_solta(monkeypatch):
    def armar(comprimento, x=1.0, y=1.3):
        original = grelha._Gerador.ligar_pelas_bordas

        def ligar(self):
            original(self)
            laje = self.pav.lajes[0]
            org = ct.OrigemAnalitica(laje.id, laje.revisao, "barra", None, self.k, 1, "malha_x")
            modelo = next(b for b in self.barras if b.tipo == "grelha_laje")
            a = self.no(x, y, org, apoio="teste_a")
            b = self.no(x + comprimento, y, org, apoio="teste_b")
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


def test_trecho_solto_dentro_da_quina_das_vigas_sai(com_barra_solta):
    """D-3857: vigas de 20 cm; a barra de 0,10 m cabe no círculo de 0,10 m em volta da quina (4,0; 2,5) (0,08 e 0,054 m); a 0,20 m
    da quina não cabe e segue erro."""
    proj, ed, cob, _laje = _caso()
    com_barra_solta(0.10, 3.93, 2.54)
    s = _gerar(proj, ed, cob)
    assert s.erros == [] and any(d.codigo == "K3-LASCA-SOLTA" for d in s.diagnosticos)
    com_barra_solta(0.10, 3.75, 2.30)
    assert "K3-SEM-APOIO" in {d.codigo for d in _gerar(proj, ed, cob).erros}


def test_trecho_solto_na_ponta_livre_ou_de_laje_inteira_continua_erro(com_barra_solta):
    """D-3857: a 8 cm da ponta livre de uma viga de 60 cm não há quina; na quina, acima de 0,20 m de barras também não sai."""
    proj, ed, cob, _laje = _caso()
    cob.vigas.append(el.Viga("VB", b=0.60, h=0.50, pontos=[(4.0, 1.25), (6.0, 1.25)]))
    com_barra_solta(0.10, 6.05, 1.25)
    assert "K3-SEM-APOIO" in {d.codigo for d in _gerar(proj, ed, cob).erros}
    for v in cob.vigas:
        v.b = 0.60
    com_barra_solta(0.25, 3.87, 2.54)
    assert "K3-SEM-APOIO" in {d.codigo for d in _gerar(proj, ed, cob).erros}


def test_lasca_nao_poe_barras_em_volta_da_laje(monkeypatch):
    """D-3897: com a lasca de 1 cm já na grelha, presa à borda x = 4,0, `ligar_pelas_bordas` não corre as barras do contorno (376 na L401 da OBRA-6; nenhuma no
    FOR0006M.GRE do TQS): sobram as mesmas barras da grelha sem ela. O trecho solto de 0,30 m continua a pedir as bordas."""
    proj, ed, cob, _laje = _caso()
    limpa = _gerar(proj, ed, cob)
    original, chamadas = grelha._Gerador.ligar_pelas_bordas, []

    def ligar(self, comprimento):
        laje = self.pav.lajes[0]
        org = ct.OrigemAnalitica(laje.id, laje.revisao, "barra", None, self.k, 1, "malha_x")
        modelo = next(b for b in self.barras if b.tipo == "grelha_laje")
        a, b = self.no(4.0 - comprimento, 1.3, org, apoio="teste_a"), self.no(4.0, 1.3, org, apoio="teste_b")
        self.barra("grelha_laje", a, b, modelo.secao_id, modelo.material_id, [org], 1.0)
        antes = len(self.barras)
        original(self)
        chamadas.append(len(self.barras) - antes)
    for comprimento in (0.01, 0.30):
        monkeypatch.setattr(grelha._Gerador, "ligar_pelas_bordas", lambda self, c=comprimento: ligar(self, c))
        s = _gerar(proj, ed, cob)
        if comprimento == 0.01:
            assert len(s.barras) == len(limpa.barras) and s.erros == []
    assert chamadas[0] == 0 and chamadas[1] > 0
