"""VI.10f5 (D-2056, OBRA-7 08-TIPO-03, L601 com `grelha_nervurada_celulas_tqs`): trecho reto de laje preso entre dois
furos, sem cruzamento nenhum e sem apoio (a nervura x = 39,775 entre o F36 e o F57, 0,47 m), sai da grelha com o aviso
K3-TRECHO-ISOLADO; antes a grelha inteira era recusada (K3-SEM-APOIO, mecanismo).

Caso: a laje de 4 × 2,5 m do `test_grelha_pavimento._caso` com uma barra de laje solta acrescentada (dois nós próprios,
sem ligação), como no teste da D-1425, e dois furos pequenos (0,10 × 0,10) postos na lista de vazios da planta, um em
cada ponta da barra. Oráculo por contagem à mão:
- barra de 0,47 m com as duas pontas na borda dos furos: sai; a grelha monta, com o aviso, e tem as mesmas barras e
  nós do caso sem ela;
- a mesma barra com um só furo (a outra ponta no meio da laje): fica; segue o erro K3-SEM-APOIO (pode ser laje de
  verdade sem apoio, a regra da D-1425 não muda);
- barra de 1,20 m entre os dois furos (acima de `TRECHO_ISOLADO` = 1,0 m): fica; segue o erro.
"""
import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import grelha
from test_grelha_pavimento import _caso, _gerar

X, Y0 = 1.0, 1.0


def _furo(y0, y1):
    return [(X - 0.05, y0), (X + 0.05, y0), (X + 0.05, y1), (X - 0.05, y1)]


@pytest.fixture
def com_trecho(monkeypatch):
    def armar(comprimento, furos):
        original = grelha._Gerador.ligar_pelas_bordas
        regioes = grelha._Gerador._regioes_de_laje

        def ligar(self):
            original(self)
            laje = self.pav.lajes[0]
            org = ct.OrigemAnalitica(laje.id, laje.revisao, "barra", None, self.k, 1, "malha_y")
            modelo = next(b for b in self.barras if b.tipo == "grelha_laje")
            a = self.no(X, Y0, org, apoio="teste_a")
            b = self.no(X, Y0 + comprimento, org, apoio="teste_b")
            self.barra("grelha_laje", a, b, modelo.secao_id, modelo.material_id, [org], 1.0)

        def com_furos(self, so_macicas=False):
            lajes, aberturas = regioes(self, so_macicas)
            return lajes, aberturas + [_furo(y0, y1) for y0, y1 in furos(comprimento)]
        monkeypatch.setattr(grelha._Gerador, "ligar_pelas_bordas", ligar)
        monkeypatch.setattr(grelha._Gerador, "_regioes_de_laje", com_furos)
    return armar


def _dois(c):
    return [(Y0 - 0.10, Y0), (Y0 + c, Y0 + c + 0.10)]


def test_trecho_entre_dois_furos_sai_com_aviso(com_trecho):
    proj, ed, cob, _laje = _caso()
    limpa = _gerar(proj, ed, cob)
    com_trecho(0.47, _dois)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert any(d.codigo == "K3-TRECHO-ISOLADO" for d in s.diagnosticos)
    assert len(s.barras) == len(limpa.barras) and len(s.nos) == len(limpa.nos)


def test_trecho_com_ponta_no_meio_da_laje_continua_erro(com_trecho):
    proj, ed, cob, _laje = _caso()
    com_trecho(0.47, lambda c: [(Y0 - 0.10, Y0)])
    s = _gerar(proj, ed, cob)
    assert "K3-SEM-APOIO" in {d.codigo for d in s.erros}


def test_trecho_longo_entre_furos_continua_erro(com_trecho):
    proj, ed, cob, _laje = _caso()
    com_trecho(1.20, _dois)
    s = _gerar(proj, ed, cob)
    assert "K3-SEM-APOIO" in {d.codigo for d in s.erros}


@pytest.mark.parametrize("folga, sai", [(0.0, True), (0.05, False)])
def test_trecho_entre_o_furo_e_o_fim_do_macico(com_trecho, folga, sai):
    """D-2933 (OBRA-7, L601 junto do P15): barra de 0,14 m com uma ponta no furo e a outra a meio intereixo (0,31 m) do
    centro de um vazio da nervurada, onde o maciço acaba: sai como o trecho entre furos. A 0,05 m dali, continua erro."""
    from estructo.modelo.elementos import FormaNervura, NervuraLaje, VazioLaje
    proj, ed, cob, laje = _caso()
    limpa = _gerar(proj, ed, cob)
    forma = FormaNervura("62", "teste", "bidirecional", 0.15, 0.62, 0.495, 0.445, 0.62, 0.495, 0.445)
    laje.nervura = NervuraLaje(forma, 0.07, 0.0, 0.0, [VazioLaje((X, Y0 + 0.14 + 0.31 + folga))])
    com_trecho(0.14, lambda c: [(Y0 - 0.10, Y0)])
    s = _gerar(proj, ed, cob)
    if sai:
        assert s.erros == [] and any(d.codigo == "K3-TRECHO-ISOLADO" for d in s.diagnosticos)
        assert len(s.barras) == len(limpa.barras) and len(s.nos) == len(limpa.nos)
    else:
        assert "K3-SEM-APOIO" in {d.codigo for d in s.erros}
