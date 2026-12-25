"""RE.1 (24/12/2026): memorial e relatório mais enxutos sem perder informação (pedido do Eng. Rodrigo). Sem cálculo novo:
os aproveitamentos esperados são a divisão, à mão, dos dois números escritos na conta."""
from __future__ import annotations

import pytest

from estructo import memoria as me
from estructo import memoria_enxuta as mx


def _v(nome, comb, conta, situacao=me.ATENDE, **k):
    return me.Verificacao(nome, None, None, "", "NBR 6118:2023, 19.4.1", situacao, combinacao=comb, calculo=conta, **k)


@pytest.mark.parametrize("conta, esperado", [
    ("VSd = 5,00 tf ≤ VRd1 = 10,00 tf", 0.5),
    ("Ac/A = 80 % ≥ 50 %", 50 / 80),
    ("P1: τSd = 1,0 MPa ≤ τRd2 = 5,0 MPa; P2: τSd = 2,0 MPa ≤ τRd2 = 5,0 MPa.", 0.4),        # o maior
    ("nó (CCC) (só informativo: σ = 9 MPa ≤ 10 MPa); σ = 1,0 MPa ≤ fcd2 = 10,0 MPa", 0.1),     # parênteses não contam
    ("σct = 0,5 MPa ≤ 0,85·fctk,inf/(1,2·γc) = 1,0 MPa (24.5.2.1)", 0.5),
    ("T = 4,0 tf ≤ 8,0 tf, s = 1 cm", 0.5),
    ("VSd = 15,0 tf > VRd1 = 10,0 tf; VRd2 = 90,0 tf", 1.5),
    ("Sapata rígida: distribuição plana admitida (22.6.1).", None)])
def test_aproveitamento_da_conta(conta, esperado):
    r = mx.aproveitamento_do_texto(conta)
    assert r is None if esperado is None else r == pytest.approx(esperado)


def test_so_a_combinacao_que_governa():
    vs = [_v("Cortante", "ELU1", "VSd = 5,00 tf ≤ VRd1 = 10,00 tf"), _v("Cortante", "ELU2, ELU3", "VSd = 8,00 tf ≤ VRd1 = 10,00 tf"),
          _v("Outra", "ELU1", "a = 1,0 ≤ b = 2,0")]
    saida = mx.so_a_que_governa(vs)
    assert [(v.nome, v.combinacao) for v in saida] == [("Cortante", "ELU2, ELU3"), ("Outra", "ELU1")]
    assert saida[0].calculo.endswith("Governa entre 3 combinações; as demais também atendem.")
    assert saida[1].calculo == "a = 1,0 ≤ b = 2,0"


def test_as_que_nao_atendem_aparecem_todas():
    vs = [_v("Cortante", "ELU1", "VSd = 12,00 tf > VRd1 = 10,00 tf", me.NAO_ATENDE),
          _v("Cortante", "ELU2", "VSd = 15,00 tf > VRd1 = 10,00 tf", me.NAO_ATENDE),
          _v("Cortante", "ELU3", "VSd = 9,00 tf ≤ VRd1 = 10,00 tf")]
    saida = mx.so_a_que_governa(vs)
    assert [v.combinacao for v in saida] == ["ELU2", "ELU3"]                # a que atende não some nem se mistura
    assert "Também não atende em ELU1 (1,20)." in saida[0].calculo


def test_sem_numero_que_ordene_todas_ficam():
    vs = [_v("Distribuição", "ELU1", "plana"), _v("Distribuição", "ELU2", "VSd = 1,0 tf ≤ 2,0 tf"),
          _v("Dados", "ELU1", "falta A", me.NAO_VERIFICADO), _v("Dados", "ELU2", "falta B", me.NAO_VERIFICADO)]
    assert mx.so_a_que_governa(vs) == vs


def test_combinacoes_em_series():
    todas = [f"ELU{k}" for k in range(1, 7)] + ["CAR1", "CAR2"]
    assert mx.combinacoes_curtas("ELU1, ELU2") == "ELU1, ELU2"
    assert mx.combinacoes_curtas("ELU1, ELU2 (VTN), ELU3, ELU4 (VTN), ELU5") == "ELU1, ELU3 e ELU5; ELU2 e ELU4 (VTN)"
    assert mx.combinacoes_curtas("ELU1, ELU2, ELU3, ELU5", todas) == "ELU1 a ELU3 e ELU5"
    assert mx.combinacoes_curtas(", ".join(todas[:6]), todas) == "todas as 6 ELU"
    assert mx.combinacoes_curtas("fogo, ELU1, ELU2, ELU3") == "fogo, ELU1, ELU2, ELU3"


def test_nota_repetida_vira_o_item_e_a_medida_fica():
    n = mx.NotasDoDocumento()
    nota = "O contato entre o pilar e a sapata é tratado como região de compressão confinada."
    a = n.conta(f"Nd = 1,0 tf ≤ 2,0 tf. {nota}", "4.1.6")
    b = n.conta(f"Nd = 1,5 tf ≤ 2,0 tf. {nota} A altura útil da seção equivalente nesta direção é d = 0,59 m.", "4.2.6")
    c = n.conta("Nd = 1,6 tf ≤ 2,0 tf. A altura útil da seção equivalente nesta direção é d = 0,59 m.", "4.3.6")
    assert a.endswith(nota)
    assert b == ("Nd = 1,5 tf ≤ 2,0 tf. A altura útil da seção equivalente nesta direção é d = 0,59 m. Notas: ver 4.1.6.")
    assert c.endswith("d = 0,59 m.")                                   # frase com número do elemento nunca sai


def test_pendencias_e_avisos_juntos():
    p = mx.pendencias_juntas(["Sapata S1: há X.", "Sapata S1 (VA1): há X.", "Bloco B1: há Y.", "solta"],
                             ["Sapata S1", "Sapata S1 (VA1)", "Bloco B1"])
    assert p == ["Sapata S1 e Sapata S1 (VA1): há X.", "Bloco B1: há Y.", "solta"]
    a = mx.avisos_juntos(["Vão 1: As calculada (0,50 cm²) menor que As,min (1,39 cm²): adotada As,min.", "furo F1",
                          "Apoio P2: As calculada (0,50 cm²) menor que As,min (1,39 cm²): adotada As,min."])
    assert len(a) == 2 and a[0].startswith("Vão 1 e Apoio P2: As calculada menor que As,mín") and a[1] == "furo F1"


def test_sinal_da_conta_do_motor_pelos_numeros():
    from estructo.fundacoes.sapatas.memoria_sapata import texto_do_motor
    # atende com estribos: a comparação com VRd1 não pode sair «≤»; 98,0665 kN = 10,00 tf e 49,03325 kN = 5,00 tf
    assert texto_do_motor("VSd = 98.0665 kN ≤? VRd1 = 49.03325 kN (19.4.1)", True) == "VSd = 10,00 tf > VRd1 = 5,00 tf (19.4.1)"
    assert "0,300 m ≥ máx(h/3; 0,15) = 0,267 m" in texto_do_motor("h0 = 0.300 m ≥? máx(h/3; 0.15) = 0.267 m; 48° ≤? 30°", False)
    assert "×" in texto_do_motor("a ≤? b", False) and "≤" in texto_do_motor("a ≤? b", True)


def _memorial(tmp_path, memorias, nivel):
    from pypdf import PdfReader

    from estructo.desenho import memorial_pdf as mp
    from estructo.modelo import emissao as em
    from tests.test_memorial_p9e_p9f import _com_elementos
    projeto, e, _, _ = _com_elementos()
    caminho = tmp_path / f"{nivel}.pdf"
    mp.gerar_pdf(projeto, e, em.Folha("M", em.CONTEUDO_MEMORIAL, "A4"), memorias, caminho, nivel)
    return " ".join(" ".join(p.extract_text() for p in PdfReader(caminho).pages).split())


def test_memorial_intermediario_e_completo(tmp_path):
    """O Intermediário traz só a que governa e as seções de uma verificação juntas; o Completo traz as três."""
    ms = []
    for nome in ("Sapata S1", "Sapata S2"):
        ms.append(me.Memoria(nome, nome, "Fundações", secoes=[
            me.Secao("Dados", [me.ChaveValor([("Base", "2 × 2 m")])]),
            me.Secao("Flexão", [me.Paragrafo("Critério de cálculo comum a todas as sapatas do edifício."),
                                _v("Armadura", "ELU1", "x = 1,0 ≤ 2,0")]),
            me.Secao("Cortante", [_v("Cortante", f"ELU{k}", f"VSd = {k},00 tf ≤ VRd1 = 10,00 tf") for k in (1, 2, 3)]),
            me.Secao("Punção", [_v("Punção", "ELU1", "τSd = 1,0 MPa ≤ 2,0 MPa")])]))
    meio, tudo = (_memorial(tmp_path, ms, n) for n in ("Intermediário", "Completo"))
    assert "VSd = 3,00 tf" in meio and "VSd = 1,00 tf" not in meio and "Governa entre 3 combinações" in meio
    assert "4.1.3 a 4.1.4 Verificações" in meio and "4.1.3 Cortante" in meio
    assert meio.count("Critério de cálculo comum") == 1 and "Critérios de cálculo: ver 4.1.2." in meio
    assert all(f"VSd = {k},00 tf" in tudo for k in (1, 2, 3)) and tudo.count("Critério de cálculo comum") == 2


def test_relatorio_secoes_seguidas_na_mesma_folha(tmp_path, qtbot):
    """As seções curtas continuam na folha da anterior; o texto de cada uma sai uma vez e na ordem, sem sobrepor."""
    from pypdf import PdfReader

    from estructo_ui import relatorio_pdf as rp
    pags = [(str(k), f"<h1>Elemento {k}</h1>" + "<p>linha</p>" * 12) for k in range(1, 7)]
    junto = rp.exportar(str(tmp_path / "a.pdf"), None, pags, titulo="T", edificio="E", rodape="r",
                        seguidas={str(k) for k in range(2, 7)})
    solto = rp.exportar(str(tmp_path / "b.pdf"), None, pags, titulo="T", edificio="E", rodape="r")
    assert solto.folhas == 6 and junto.folhas < 6 and junto.folhas == len(PdfReader(tmp_path / "a.pdf").pages)
    alturas = []
    for n, p in enumerate(PdfReader(tmp_path / "a.pdf").pages, 1):
        p.extract_text(visitor_text=lambda t, cm, tm, *_r, n=n: alturas.append((n, t.strip())) if "Elemento" in t else None)
    assert [f for _c, f in junto.secoes] == sorted(f for _c, f in junto.secoes)
    assert len(alturas) == 6


def test_enxugar_pagina_do_elemento():
    from estructo import relatorio_completo as rc
    html = ('<h2>Armaduras</h2><p class="nota">Nota comum.</p><h2>Memória de cálculo</h2><table>longa</table>'
            "<h2>Avisos (2)</h2><ul style='x'><li>a.</li><li>b.</li></ul>")
    notas: dict[str, str] = {}
    a, b = rc.enxugar(html, "6.1", notas), rc.enxugar(html, "6.2", notas)
    assert "Nota comum." in a and "longa" not in a and "<li>a.</li>" in a and "Avisos (2)" in a
    assert "Nota comum." not in b and "Notas: ver 6.1." in b


# --- RE.2 (24/12/2026) ---------------------------------------------------------------------------------------------------
def test_criterio_copiado_do_padrao_nao_e_alterado():
    """O edifício novo copia todos os critérios: só o que tem valor diferente do padrão do programa entra na tabela."""
    from estructo.aplicacoes import memorial_descritivo as md
    from estructo.modelo import Criterio
    from tests.test_memorial_p9e_p9f import _com_elementos
    projeto, e, _, _ = _com_elementos()
    assert len([c for c in projeto.criterios if c.alvo == e.id]) > 100       # a cópia existe
    assert md.criterios_de_projeto(projeto, e).blocos[0].texto.startswith("Nenhum critério alterado")
    gc = next(c for c in projeto.criterios if c.alvo == e.id and c.chave == "gama_c")
    projeto.criterios[projeto.criterios.index(gc)] = Criterio("gama_c", 1.5, "edifício", e.id)
    linhas = md.criterios_de_projeto(projeto, e).blocos[0].linhas
    assert [x[1] for x in linhas] == ["1,5"] and e.nome in linhas[0][2] and e.id not in linhas[0][2]


def test_hipotese_identica_sai_uma_vez():
    from estructo.memoria_enxuta import hipoteses_uma_vez
    vistas = {}
    assert hipoteses_uma_vez(["P1: contorno aberto", "As ≥ 1,52 cm²"], "Punção P1", "4.1", vistas) == [
        "P1: contorno aberto", "As ≥ 1,52 cm²"]
    assert hipoteses_uma_vez(["P2: contorno aberto", "As ≥ 3,69 cm²"], "Punção P2", "4.2", vistas) == [
        "As ≥ 3,69 cm²", "Igual à do item 4.1 (1)."]             # valor diferente sai por extenso
    assert hipoteses_uma_vez(["P3: contorno aberto", "As ≥ 3,69 cm²"], "Punção P3", "4.3", vistas) == [
        "Igual à do item 4.1 (1).", "Igual à do item 4.2 (1)."]


def test_pendencia_com_o_nome_repetido_junta():
    assert mx.pendencias_juntas(["Punção P1: P1: há X", "Punção P2: P2: há X"], ["Punção P1", "Punção P2"]) == [
        "Punção P1 e Punção P2: há X"]
