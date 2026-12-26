"""P.7b: carimbo provisório por campos (D-263, tamanho da D-14), «folha n de N», código pela nomenclatura, escala
«indicada».

Oráculos à mão:
- A1: carimbo (651, 10, 831, 130) (P.7a). Layout de 180 × 120 mm: a célula «folha» ocupa x 0–40 e y 0–14 do carimbo
  → (651, 10, 691, 24); o título ocupa x 0–180 e y 28–48 → (651, 38, 831, 58); o valor de uma célula começa 1,5 mm
  à direita e 2 mm acima do canto inferior esquerdo: folha em (652,5; 12,0).
- Carimbo de 200 × 100 mm: escala x = 200/180, y = 100/120; a célula «folha» mede 40 × 200/180 = 44,44 por
  14 × 100/120 = 11,67 mm.
- Ajuste do texto: largura estimada = n.º de caracteres × 0,7 × altura. Título de 100 caracteres a 3,5 mm na célula
  de 180 mm (útil 180 − 3 = 177): 100 × 0,7 × 3,5 = 245 > 177 → altura 177 / 70 = 2,5286 mm. Com 300 caracteres a
  altura cairia a 177 / 210 = 0,843 < 1,5 mm (mínimo): fica 1,5 mm e cabem 177 / (0,7 × 1,5) = 168,57 → 168
  caracteres, 167 do texto e «…».
- Código «EST-<sigla>-<n.º da folha com 2 dígitos>»: folha do edifício → GER; Térreo → TER (hipótese D-342).
"""
from __future__ import annotations

import pytest

from estructo.desenho import carimbo as cb
from estructo.desenho import folha as fl
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cm
from estructo.modelo.emissao import Folha, emitir
from estructo.modelo.pranchas import CriteriosPranchas, validar_criterios_pranchas
from tests.test_folha_p7a import _doc


def _projeto():
    from tests.test_elementos_fisicos import _edificio
    projeto = Projeto(obra=Obra("Residencial Aurora", cliente="Construtora X", cidade="Cuiabá", uf="MT",
                                autores=["Eng. A", "Eng. B"]))
    ed = adicionar_edificio(projeto, _edificio())
    terreo = next(p for p in ed.pavimentos if p.nome == "Térreo")
    ed.folhas += [Folha("Locação", "Locação", "A1"), Folha("Fundações", "Armação de fundações", "A1", terreo.id)]
    return projeto, ed, cm.Historico(projeto)


def test_campos_do_carimbo():
    projeto, ed, hist = _projeto()
    f1, f2 = ed.folhas
    d1, d2 = cb.dados_do_carimbo(projeto, ed, f1), cb.dados_do_carimbo(projeto, ed, f2)
    assert (d1["folha"], d2["folha"]) == ("1/2", "2/2")
    assert (d1["codigo"], d2["codigo"]) == ("001-SCO-PE-PLA-FOR-LOC-R00", "002-SCO-PE-ARM-FUN-TER-R00")   # sem sigla de obra (EO.5, D-1350)
    assert d1["obra"] == "Residencial Aurora" and d1["cliente"] == "Construtora X" and d1["local"] == "Cuiabá/MT"
    assert d1["autores"] == "Eng. A, Eng. B" and d1["formato"] == "A1"
    assert (d1["revisao"], d1["data"], d1["escala"]) == ("—", "", "—")
    # P.7o (referências 005, 011, 028): no carimbo do escritório, o pavimento (ou o elemento) em cima e o título embaixo
    assert d1["titulo"] == ["Locação", "Locação"] and d2["titulo"] == ["Térreo", "Fundações"]
    assert d1["fck"] == "fck = 30 MPa"
    ed.fck_fundacoes = 35.0
    assert cb.dados_do_carimbo(projeto, ed, f2)["fck"] == "fck = 35 MPa"
    emitir(f1, "14/11/2026")
    d1 = cb.dados_do_carimbo(projeto, ed, f1)
    assert (d1["revisao"], d1["data"]) == ("R00", "14/11/2026") and d1["revisoes"] == [("R00", "14/11/2026", "Emissão inicial da prancha")]


def test_escala_unica_ou_indicada():
    projeto, ed, hist = _projeto()
    f = ed.folhas[0]
    s1, s2 = _doc("S1"), _doc("S2")
    for d in (s1, s2):
        hist.executar(fl.documento_no_projeto(ed, d))
    hist.executar(fl.inserir_vista(ed, f.id, s1.id))
    assert cb.dados_do_carimbo(projeto, ed, f)["escala"] == "1:50"
    hist.executar(fl.inserir_vista(ed, f.id, s2.id))
    assert cb.dados_do_carimbo(projeto, ed, f)["escala"] == "1:50"            # duas vistas na mesma escala
    hist.executar(fl.alterar_vista(ed, ed.vistas_folha[1].id, escala=25))
    assert cb.dados_do_carimbo(projeto, ed, f)["escala"] == "INDICADA"


def test_desenho_do_carimbo_no_a1():
    projeto, ed, hist = _projeto()
    f = ed.folhas[0]
    # P.7m5: oráculo do carimbo provisório (P.7b), que continua como opção nos critérios; o do escritório está em test_carimbo_escritorio_p7m5
    c = CriteriosPranchas(modelo_carimbo="Provisório")
    p = fl.papel("A1", c)
    elementos = cb.desenhar(p, cb.dados_do_carimbo(projeto, ed, f), c)
    celulas = cb.celulas(p)
    assert celulas["folha"] == pytest.approx((651.0, 10.0, 691.0, 24.0))
    assert celulas["titulo"] == pytest.approx((651.0, 38.0, 831.0, 58.0))
    assert all(fl._dentro(r, p.carimbo) for r in celulas.values())
    valor = next(e for e in elementos if e.tipo == "texto" and e.campo == "folha" and not e.rotulo)
    assert valor.texto == "1/2"
    assert valor.pontos[0] == pytest.approx((652.5, 12.0)) and valor.altura == pytest.approx(2.5)
    titulos = [e for e in elementos if e.tipo == "texto" and e.campo == "titulo" and not e.rotulo]
    assert [t.texto for t in titulos] == ["Locação", "Locação"] and titulos[0].altura == pytest.approx(3.5)
    # contorno do carimbo e nenhuma linha repetida
    linhas = [tuple(map(tuple, e.pontos)) for e in elementos if e.tipo == "linha"]
    assert len(linhas) == len({tuple(sorted(l)) for l in linhas})
    assert ((651.0, 130.0), (831.0, 130.0)) in linhas or ((831.0, 130.0), (651.0, 130.0)) in linhas
    assert all(fl._dentro((*e.pontos[0], *e.pontos[0]), p.carimbo) for e in elementos)


def test_selo_dos_criterios():
    c = CriteriosPranchas(largura_selo=200.0, altura_selo=100.0, modelo_carimbo="Provisório")
    p = fl.papel("A1", c)
    r = cb.celulas(p)["folha"]
    assert (r[2] - r[0], r[3] - r[1]) == pytest.approx((44.444444, 11.666667))


def test_texto_longo_encolhe_ou_corta():
    assert cb.ajustar("x" * 100, 180.0, 3.5) == ("x" * 100, pytest.approx(2.528571, abs=1e-6))
    texto, altura = cb.ajustar("y" * 300, 180.0, 3.5)
    assert altura == 1.5 and texto == "y" * 167 + "…"
    assert cb.ajustar("curto", 40.0, 2.5) == ("curto", 2.5)


def test_criterios_do_carimbo():
    c = CriteriosPranchas()
    assert (c.disciplina_codigo, c.modelo_codigo) == ("EST", "{numero:03d}-{agente}-{fase}-{obra}-{planos}-{elemento}-{pavimento}-R{revisao:02d}")
    assert (c.altura_texto_carimbo, c.altura_titulo_carimbo) == (2.5, 3.5)
    assert validar_criterios_pranchas(CriteriosPranchas(modelo_codigo="{bloco}"))
    assert validar_criterios_pranchas(CriteriosPranchas(altura_texto_carimbo=0.5))
    projeto, ed, hist = _projeto()
    projeto.criterios_pranchas = CriteriosPranchas(disciplina_codigo="E", modelo_codigo="{numero:03d}-{disciplina}")
    assert cb.dados_do_carimbo(projeto, ed, ed.folhas[1])["codigo"] == "002-E"


def test_carimbo_leva_varios_clientes_com_documento_e_o_crea_dos_autores():
    """Pedido de 21/11/2026: clientes «Nome | CPF/CNPJ» e autores «Nome | CREA» chegam ao carimbo."""
    projeto, ed, _hist = _projeto()
    projeto.obra = Obra("Residencial", clientes=["Ana | 52998224725", "Construtora Alfa | 11.222.333/0001-81"],
                        autores=["Eng. Rodrigo | CREA 1234567/D-MT"])
    dados = cb.dados_do_carimbo(projeto, ed, ed.folhas[0])
    assert dados["cliente"] == "Ana / Construtora Alfa"
    assert dados["documento_cliente"] == "529.982.247-25 / 11.222.333/0001-81"
    assert dados["autores"] == "Eng. Rodrigo"
    assert cb._autor(dados["autores_lista"][0]) == ("Eng. Rodrigo", "CREA 1234567/D-MT")


def test_numeracao_a_partir_da_primeira_folha():
    """17/12/2026 (OBRA-15: pranchas a partir da 037): com a primeira folha 37, a 1.ª da lista é 037 e a 2.ª 038, no
    carimbo («37/38») e no código; a chamada de detalhe usa o mesmo número."""
    from estructo.desenho import chamada_detalhe as chd
    projeto, ed, _hist = _projeto()
    ed.primeira_folha = 37
    f1, f2 = ed.folhas
    d1, d2 = cb.dados_do_carimbo(projeto, ed, f1), cb.dados_do_carimbo(projeto, ed, f2)
    assert (d1["folha"], d2["folha"]) == ("37/38", "38/38")
    assert d1["codigo"].startswith("037-") and d2["codigo"].startswith("038-")
    assert chd.numero_da_folha(ed, f2.id) == "038"
