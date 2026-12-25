"""RE.3 (24/12/2026): segunda rodada dos memoriais e relatórios enxutos (pedido do Eng. Rodrigo). Sem cálculo novo: os testes
conferem que o que sai uma vez continua no documento e que nada que não atende some."""
from __future__ import annotations

from types import SimpleNamespace

from estructo import conferencia as cf
from estructo import memoria as me
from estructo import memoria_enxuta as mx
from estructo import relatorio_completo as rc
from tests.test_memorial_enxuto_re1 import _memorial


def _viga(nome, vaos, aco="fyk = 500 MPa"):
    return me.Memoria(nome, f"Viga {nome}", "Vigas", "", [
        me.Secao("Dados da viga", [me.ChaveValor([("Vãos", vaos), ("Concreto", "C30"), ("Aço", aco), ("Cobrimento", "3,0 cm")])])])


def test_dados_iguais_saem_uma_vez_e_o_que_muda_fica_em_todos():
    ms = [_viga("V1", "4,00 m"), _viga("V2", "5,00 m"), _viga("V3", "6,00 m", "fyk = 600 MPa")]
    tabelas, saida = mx.dados_comuns(ms)
    assert tabelas == {0: ("Dados comuns às vigas", [("Concreto", "C30"), ("Cobrimento", "3,0 cm")])}
    assert [m.secoes[0].blocos[0].pares for m in saida] == [
        [("Vãos", "4,00 m"), ("Aço", "fyk = 500 MPa")], [("Vãos", "5,00 m"), ("Aço", "fyk = 500 MPa")],
        [("Vãos", "6,00 m"), ("Aço", "fyk = 600 MPa")]]
    assert len(ms[0].secoes[0].blocos[0].pares) == 4                       # a memória do motor não muda
    assert mx.dados_comuns(ms[:2]) == ({}, ms[:2])


def _lance(nome, metodo):
    return (me.Secao(f"{nome}: dados do lance", [], resumo=(("Lance", "Seção (cm)"), [nome, "20 × 40"])),
            me.Secao(f"{nome}: esbeltez", [], resumo=(("Lance", "λx", "Método"), [nome, "24,9", metodo])))


def test_dados_e_esbeltez_numa_tabela_so_com_o_mesmo_metodo():
    def grupos(*metodos):
        pares = [_lance(f"L{k}", m) for k, m in enumerate(metodos)]
        return [("1", a) for a, _b in pares], [("2", b) for _a, b in pares]
    igual = "Pilar-padrão com rigidez aproximada"
    colunas, linhas, notas = mx.juntar_colunas(*grupos(igual, igual))
    assert colunas == ["Lance", "Seção (cm)", "λx"] and linhas == [["L0", "20 × 40", "24,9"], ["L1", "20 × 40", "24,9"]]
    assert notas == [f"Método: {igual}"]
    assert mx.juntar_colunas(*grupos(igual, "Método geral (15.8.3.2)")) is None


def _pilar(situacao):
    def sec(lance):
        v = me.Verificacao("Bitola do estribo", 5.0, 5.0, "mm", "NBR 6118:2023, 18.4.3", situacao, calculo="φt = 5,0 mm ≥ 5,0 mm",
                           construtiva=True)
        return me.Secao(f"{lance}: estribos (18.4.3)", [me.Paragrafo("s ≤ 120 mm"), v])
    return me.Memoria("P1", "Pilar P1", "Pilares", "", [sec("Térreo"), sec("Tipo")])


def test_so_a_construtiva_que_atende_vira_linha(tmp_path):
    t = _memorial(tmp_path, [_pilar(me.ATENDE)], "Intermediário")
    assert "4.1.1 e 4.1.2 Estribos (18.4.3): s ≤ 120 mm. Bitola do estribo: ATENDE." in t
    t = _memorial(tmp_path, [_pilar(me.NAO_ATENDE)], "Intermediário")
    assert "φt = 5,0 mm ≥ 5,0 mm" in t and "NÃO ATENDE" in t


def test_checklist_curto_guarda_todos_os_itens(monkeypatch):
    from estructo.conferencia.lajes import MANUAL

    def it(codigo, situacao, obs="", ocorrencias=()):
        return SimpleNamespace(codigo=codigo, descricao=f"item {codigo}", situacao=situacao, observacao=obs, ocorrencias=ocorrencias)
    itens = [it("A", cf.OK, "3 conferidos"), it("B", cf.OK, "1 laje conferida à mão"), it("C", cf.NAO_VERIFICAVEL, MANUAL),
             it("D", cf.NAO_VERIFICAVEL, "sem bloco"),
             it("E", cf.ALERTA, "", (SimpleNamespace(elemento="P1", mensagem="falta barra"),))]
    monkeypatch.setattr(cf, "conferir", lambda *_a: itens)
    (cheio,), (curto,) = cf.secoes_do_memorial(None, None), cf.secoes_do_memorial(None, None, enxuto=True)
    assert [ln[0] for ln in cheio.blocos[1].linhas] == list("ABCDE")
    assert [ln[0] for ln in curto.blocos[1].linhas] == list("DE")
    textos = " ".join(b.texto for b in curto.blocos if isinstance(b, me.Paragrafo))
    assert "a conferir à mão (1): C item C." in textos and "Conferidos, OK (2): A item A [3 conferidos]; B item B [1 laje conferida à mão]." in textos


def test_ocorrencias_de_rotina_numa_linha_e_o_resto_na_lista():
    from estructo.relatorio_global import AVISO, Ocorrencia
    minima = "Vão 1: As calculada (0.50 cm²) menor que As,min (1.39 cm²): adotada As,min"
    lista = [Ocorrencia(AVISO, "Vigas", "Tipo", "V1", minima), Ocorrencia(AVISO, "Vigas", "Tipo", "V2", minima),
             Ocorrencia(AVISO, "Vigas", "Tipo", "V2", "Furo F1: confira a concretagem")]
    ficam, linhas = rc._sem_rotina(lista)
    assert ficam == lista[2:]
    assert linhas == ["Armadura mínima adotada (As calculada menor que As,mín), na página de cada elemento: Tipo: V1, V2."]


def test_notas_repetidas_numa_linha_no_fim_da_pagina():
    pagina = ('<body><p class="nota">Flecha.</p><h2>Notas de cálculo</h2><p class="nota">Armadura mínima adotada (As calculada menor '
              'que As,mín): Vão 1.</p><p class="nota">Torção: Vão 1.</p></body>')
    notas: dict = {}
    a, b = rc.enxugar(pagina, "4.1", notas), rc.enxugar(pagina, "4.2", notas)
    assert "mínima" not in a and "Flecha." in a and "Notas de cálculo" in a and "Torção: Vão 1." in a
    assert b == '<body><p class="nota">Notas: ver 4.1.</p></body>'


def test_dados_comuns_no_pdf(tmp_path):
    ms = [_viga(f"V{k}", f"{k},00 m") for k in range(1, 5)]
    t = _memorial(tmp_path, ms, "Intermediário")
    assert t.count("C30") == 1 and t.count("Dados comuns às vigas") == 1
    assert _memorial(tmp_path, ms, "Completo").count("C30") == 4


def test_limpar_tira_a_duvida_com_item_e_guarda_o_conservador():
    from estructo.memoria import limpar
    assert limpar("acidental 3,0 kN/m² (D-891 item 2, CONSERVADOR)") == "acidental 3,0 kN/m² (CONSERVADOR)"
    assert limpar("ancorada com ℓb = 22 cm (D-891 item 9)") == "ancorada com ℓb = 22 cm"
