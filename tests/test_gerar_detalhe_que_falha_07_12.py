"""Gerar detalhamento com um detalhe que não monta (07/12/2026, emissão real da obra BOTANIQUE: o desenho de reserva do
TQS do P404 trazia a tabela de outros pilares, «P404 N1: marca repetida no elemento», e nenhuma folha da obra saía).
Oráculo à mão: sai só o detalhe que o erro nomeia; o resto do grupo monta."""
from types import SimpleNamespace as NS

from estructo.desenho import arvore_detalhes as ad
from estructo.desenho import gerar_folhas as gf


def test_tira_so_o_detalhe_nomeado_no_erro(monkeypatch):
    chamadas = []

    def puxar(_e, _f, ids, _c):
        chamadas.append(list(ids))
        if "b" in ids:
            raise ValueError("P404 N1: marca repetida no elemento")
        return NS(ids=ids)
    monkeypatch.setattr(ad, "puxar_com_continuacao", puxar)
    docs = [NS(id="a", nome="P401"), NS(id="b", nome="P404"), NS(id="c", nome="P405")]
    p, fora = gf._puxar_sem_os_que_falham(None, NS(id="f"), docs, None)
    assert p.ids == ["a", "c"]
    assert [(d.nome, e) for d, e in fora] == [("P404", "P404 N1: marca repetida no elemento")]
    assert chamadas == [["a", "b", "c"], ["a", "c"]]


def test_erro_sem_nome_tira_o_grupo(monkeypatch):
    def puxar(*_a):
        raise ValueError("folha sem área útil")
    monkeypatch.setattr(ad, "puxar_com_continuacao", puxar)
    docs = [NS(id="a", nome="V1"), NS(id="b", nome="V2")]
    p, fora = gf._puxar_sem_os_que_falham(None, NS(id="f"), docs, None)
    assert p is None and [d.nome for d, _ in fora] == ["V1", "V2"]
