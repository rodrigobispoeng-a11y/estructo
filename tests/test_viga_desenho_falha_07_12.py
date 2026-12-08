"""Uma viga cujo desenho falha não derruba o detalhamento das outras (07/12/2026, emissão real da obra BOTANIQUE:
«V425 N8: quantidade deve ser inteiro positivo» e nenhuma viga da obra saía). Oráculo à mão: V1 sai no detalhe dela,
V2 sai com a geometria e a tarja, com o aviso que nomeia a viga e o erro."""
from types import SimpleNamespace as NS

from estructo.aplicacoes import vigas_do_modelo as vm


def test_viga_que_falha_sai_com_a_tarja(monkeypatch):
    pav = NS(id="p1", nome="Térreo")
    v1 = NS(id="v1", nome="V1", igualado=False, pontos=[(0, 0), (4, 0)], b=0.14, h=0.4)
    v2 = NS(id="v2", nome="V2", igualado=False, pontos=[(0, 1), (3, 1)], b=0.14, h=0.4)

    def ok(nome):
        return NS(nome=nome, pavimento_id="")

    def falha(nome):
        raise ValueError("V2 N8: quantidade deve ser inteiro positivo")
    feitas = [(v1, NS(nome="V1"), ok), (v2, NS(nome="V2"), falha)]
    monkeypatch.setattr(vm, "_dimensionadas", lambda *a: ([(pav, feitas)], []))
    docs, avisos = vm.documentos(NS(), NS(pavimentos=[pav], pilares=[]), {}, None, False)
    assert [d.nome for d in docs] == ["V1", "V2"]
    assert docs[0].pavimento_id == "p1" and docs[1].pavimento_id == "p1"
    assert any("V2" in a and "quantidade deve ser inteiro positivo" in a for a in avisos)
    assert getattr(docs[1], "tipo", "") == "armadura_viga"
