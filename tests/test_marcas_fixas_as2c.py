"""AS.2c: os nomes dos detalhes típicos na obra de verdade. O nó que ganha ou perde uma peça, a torre sem pilares, os décimos de milímetro do
arquivo de fabricação e a chapa que só muda de espessura.

Os casos vieram de uma obra de verdade; aqui eles se repetem no galpão da MET.21b e em peças de mentira."""
from __future__ import annotations

import json

import pytest

from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_nomes as nm
from estructo.aplicacoes import metalica_nos as mn
from estructo.aplicacoes import numerar_pecas as np_
from estructo.desenho import etapas_detalhamento as etapas
from estructo.modelo import Criterio, arquivo
from estructo.modelo import comandos as cm
from estructo.modelo import marcas_fixas as mf
from tools.bench.capturar_met21b import galpao


@pytest.fixture
def numerado():
    p, e = galpao()
    h = cm.Historico(p)
    h.executar(np_.numerar(e, p.criterios))
    return p, e, h


def _espessuras(p, e, topo=16.0, simples=9.5) -> None:
    p.criterios[:] = [c for c in p.criterios if c.chave not in ("metalicas_detalhe_chapa_topo", "metalicas_detalhe_chapa_simples")]
    p.criterios += [Criterio("metalicas_detalhe_chapa_topo", topo, "edifício", e.id), Criterio("metalicas_detalhe_chapa_simples", simples, "edifício", e.id)]


def _no(numero, lugares, forma="a", chapas=(), **k):
    return nm.Grupo(mf.NO, None, list(lugares), forma, numero, ficha={"chapas": [["A36", t] for t in chapas]}, **k)


def _fixa(marca, lugares, forma="a", chapas=(), classe=mf.NO):
    return mf.MarcaFixa(marca, classe, forma, list(lugares), {"chapas": [["A36", t] for t in chapas]})


# --- a espessura das chapas ---------------------------------------------------------------------------------------------
def test_so_a_espessura_da_chapa_muda_e_o_detalhe_avisa(numerado):
    p, e, h = numerado
    antes = {t.nome: t.quantidade for t in md.montar(e, p.criterios).ligacoes}
    _espessuras(p, e, topo=19.0, simples=12.5)
    obra = md.montar(e, p.criterios)
    assert {t.nome: t.quantidade for t in obra.ligacoes} == antes                # o nome fica
    (aviso,) = obra.nomes.avisos()
    assert "DET." in aviso and "mudaram" in aviso and "para" in aviso and ("12,5 mm" in aviso or "19 mm" in aviso)
    assert any("DET." in a and "mudaram" in a for a in md.documentos(e, p.criterios, md.Escolha())[1])
    h.executar(np_.numerar(e, p.criterios))
    assert not md.montar(e, p.criterios).nomes.avisos()


def test_desenho_do_detalhe_que_mudou_fica_a_refazer(numerado):
    p, e, h = numerado
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    _espessuras(p, e, topo=19.0, simples=12.5)
    mudaram = {g.nome.replace("DET.", "Detalhe") for g in md.montar(e, p.criterios).nomes.grupos if g.mudou and g.classe == mf.NO}
    h.executar(np_.numerar(e, p.criterios))
    velhos = {d.nome for d in e.documentos if d.desatualizado}
    assert mudaram and mudaram <= velhos and "Base 01" not in velhos
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    assert not any(d.desatualizado for d in e.documentos)


@pytest.mark.parametrize(("antes", "agora", "texto"), [
    ([["A36", 9.5]], [["A36", 12.5]], "chapa de 9,5 mm para 12,5 mm"),
    ([["A36", 9.5], ["A36", 9.5], ["A36", 16.0]], [["A36", 12.5], ["A36", 12.5], ["A36", 16.0]], "chapa de 2x 9,5 mm para 2x 12,5 mm"),
    ([["A36", 9.5]], [["A572", 9.5]], "chapa de 9,5 mm A36 para 9,5 mm A572"),
    ([["A36", 9.5]], [["A36", 9.5], ["A36", 8.0]], "chapa a mais: 8 mm"),
    ([["A36", 9.5], ["A36", 8.0]], [["A36", 9.5]], "chapa a menos: 8 mm"),
    ([["A36", 12.5]], [["A36", 12.7]], ""), ([["A36", 37.5]], [["A36", 38.1]], ""), ([], [], "")])
def test_o_que_mudou_nas_chapas(antes, agora, texto):
    assert nm._mudanca(antes, agora) == texto


def test_chapa_na_beira_do_no_nao_e_mudanca():
    """A 170 mm dos parafusos, 2 mm de folga da montagem põem ou tiram a chapa do nó; engrossada, ela avisa."""
    chapa, fina = [["A36", 16.0]], [["A36", 9.5]]
    assert nm._mudanca(fina + chapa, fina, [], chapa) == "" == nm._mudanca(fina, fina + chapa, chapa, [])
    assert nm._mudanca(fina + chapa, fina, [], [["A36", 19.0]]) == "chapa a menos: 16 mm"


def test_nos_que_ficam_iguais_a_outro_detalhe_avisam():
    """Todos os do DET. 01 ganham a chapa do DET. 02: viram DET. 02, e o 01 não some calado."""
    g = _no(0, ["a+1", "a+2", "a+3", "b+1"], chapas=[12.5])
    guardadas = [_fixa("DET. 01", ["a+1", "a+2", "a+3"], chapas=[9.5]), _fixa("DET. 02", ["b+1"], chapas=[12.5])]
    nomes = nm.Nomes([g], True, nm._resolver([g], guardadas, {1, 2}))
    assert g.numero == 2 and not g.mudou and nomes.passaram == [("DET. 01", "DET. 02", 3)]
    assert "3 de DET. 01 para DET. 02" in nomes.avisos()[0]


def test_detalhe_que_recebeu_nos_de_outro_fica_a_refazer(numerado):
    """Uma viga muda e a obra é numerada; as outras a seguem: o DET. 01 acaba, e o desenho do que os recebeu tem a quantidade velha."""
    p, e, h = numerado
    vigas = e.pavimentos[-1].vigas
    h.executar(cm.alterar(e, vigas[0].id, perfil="W 310 × 52,0"))
    h.executar(np_.numerar(e, p.criterios))
    h.executar(etapas.estrutura_metalica(p, e).diferenca)
    h.executar(cm.alterar(e, vigas[0].id, perfil="W 310 × 38,7"))                # volta ao que era: os nós 11 a 13 passam a 01 a 03, e as chapas de nó 14 e 15 a 05 e 06
    obra = md.montar(e, p.criterios)
    assert obra.nomes.passaram == [(f"DET. {de}", f"DET. {para:02d}", 1) for de, para in ((11, 1), (12, 2), (13, 3), (14, 5), (15, 6))]
    h.executar(np_.numerar(e, p.criterios))
    assert {"Detalhe 01", "Detalhe 02", "Detalhe 03"} <= {d.nome for d in e.documentos if d.desatualizado}
    assert not md.montar(e, p.criterios).nomes.avisos()


def test_grupo_dividido_so_pela_espessura_fica_com_a_parte_que_nao_mudou():
    """Três dos quatro nós ganham chapa mais grossa: o número fica com o que não mudou, que já saiu na prancha assim."""
    grupos = [_no(0, "123", chapas=[12.5]), _no(0, "4", chapas=[9.5])]
    nm._resolver(grupos, [_fixa("DET. 01", "1234", chapas=[9.5])], {1})
    assert [(g.numero, g.novo, g.mudou) for g in grupos] == [(2, True, False), (1, False, False)]


def test_decimos_de_milimetro_nao_sao_revisao(numerado):
    """A placa de 12,5 mm lida como 12,7: a forma arredondada passa de 12 a 13, e a base é a mesma."""
    ficha = {"chapas": [["", 12.5]], "sem_chapas": "s"}
    g = nm.Grupo(mf.BASE, [], ["p"], "forma com 13", ficha={"chapas": [["", 12.7]], "sem_chapas": "s"})
    m = mf.MarcaFixa("BASE 01", mf.BASE, "forma com 12", ["p"], ficha)
    nm._resolver([g], [m], {1})
    assert g.numero == 1 and not g.mudou
    assert nm._marca(g) == m                                                     # numerar de novo não grava os décimos


def test_base_mais_grossa_avisa(numerado):
    p, e, _h = numerado
    p.criterios.append(Criterio("metalicas_detalhe_chapa_base", 31.5, "edifício", e.id))
    assert "BASE 01 (chapa de 25 mm para 31,5 mm)" in " ".join(md.montar(e, p.criterios).nomes.avisos())


def test_obra_numerada_antes_da_ficha_nao_ganha_aviso_falso(numerado):
    p, e, h = numerado
    for m in e.numeracao_metalica[0].marcas:
        if m.classe in nm.NOMES:
            m.ficha = {}
    assert not md.montar(e, p.criterios).nomes.avisos()
    h.executar(np_.numerar(e, p.criterios))                                      # daqui em diante as chapas contam
    assert all(m.ficha.get("chapas") is not None for m in e.numeracao_metalica[0].marcas if m.classe in (mf.NO, mf.BASE))


def test_ficha_vai_no_arquivo_do_projeto(numerado, tmp_path):
    p, e, _h = numerado
    arquivo.salvar(p, tmp_path / "a.estructo")
    lido = arquivo.abrir(tmp_path / "a.estructo").edificios[0]
    assert lido.numeracao_metalica[0].marcas == e.numeracao_metalica[0].marcas
    assert json.dumps([m.ficha for m in lido.numeracao_metalica[0].marcas])
    assert not md.montar(lido, p.criterios).nomes.avisos()


def test_chapas_do_no_sao_as_que_contam(numerado):
    """Cada nó do galpão tem as mesmas chapas dos outros de mesmo nome, com a espessura dos critérios."""
    p, e, _h = numerado
    for t in md.montar(e, p.criterios).ligacoes:
        fichas = {json.dumps(mn.chapas(n)) for n in t.nos}
        assert len(fichas) == 1 and {c[1] for c in mn.chapas(t.nos[0])[0]} <= {9.5, 16.0}


# --- o nó que muda de peças, e a torre --------------------------------------------------------------------------------------
def test_no_unico_que_perde_uma_viga_fica_com_o_nome():
    """Um nó só, no pilar, com duas vigas; sai uma delas."""
    g = _no(0, ["p1+v2"], "b")
    nm._resolver([g], [_fixa("DET. 10", ["p1+v1+v2"])], {10})
    assert (g.numero, g.novo, g.mudou) == (10, False, True)


def test_no_que_ganha_uma_viga_nao_toma_o_nome_de_quem_nao_mudou():
    grupos = [_no(0, ["p1+v1+v3"], "b"), _no(0, ["p2+v2+v4"], "a")]
    nm._resolver(grupos, [_fixa("DET. 01", ["p1+v1", "p2+v2+v4"])], {1})
    assert [(g.numero, g.novo) for g in grupos] == [(2, True), (1, False)]


def test_so_uma_peca_em_comum_nao_e_o_mesmo_no():
    g = _no(0, ["p1+v7"], "b")
    nm._resolver([g], [_fixa("DET. 01", ["p1+v1"])], {1})
    assert (g.numero, g.novo) == (2, True)


def test_no_que_continua_no_modelo_nao_empresta_o_nome():
    """O pilar com a viga em dois níveis: o encontro que segue lá não dá o número dele ao novo."""
    grupos = [_no(0, ["p1+v1"], "a"), _no(0, ["p1+v1+v2"], "b")]
    nm._resolver(grupos, [_fixa("DET. 01", ["p1+v1"])], {1})
    assert [(g.numero, g.novo) for g in grupos] == [(1, False), (2, True)]


def test_base_de_dois_pilares_que_perde_um_fica_com_o_nome():
    g = nm.Grupo(mf.BASE, [], ["p1"], "b")
    nm._resolver([g], [mf.MarcaFixa("BASE 10", mf.BASE, "a", ["p1+p2"])], {10})
    assert g.numero == 10 and g.mudou


def test_no_que_ganha_uma_viga_no_galpao_fica_com_o_nome():
    """Só a V1 do mezanino, com um nó em cada canto; depois chegam a V3 e a V5, e os dois nós mudam juntos."""
    p, e = galpao()
    pav = e.pavimentos[1]
    e.pavimentos[2].vigas.clear()
    v1, _v2, v3, _v4, v5 = pav.vigas
    pav.vigas[:] = [v1]
    cm.aplicar(e, np_.numerar(e, p.criterios))
    canto = next(g for g in md.montar(e, p.criterios).nomes.grupos if g.classe == mf.NO and any(e.pilares[0].id in i for i in g.lugares))
    pav.vigas += [v3, v5]
    agora = next(g for g in md.montar(e, p.criterios).nomes.grupos if g.classe == mf.NO and any(e.pilares[0].id in i for i in g.lugares))
    assert agora.lugares != canto.lugares and agora.numero == canto.numero and agora.mudou and not agora.novo


class _Coisa:
    def __init__(self, **campos):
        self.__dict__.update(campos)


def _peca(i):
    return _Coisa(elemento_id=i, elementos=(), perfil="W")


def test_torre_sem_pilares_fica_com_o_numero(numerado):
    """A torre que ficou só com as vigas ganhava um número novo a cada numeração."""
    p, e, h = numerado
    torre = _Coisa(pilares=[], vigas=[_peca("v1"), _peca("v2")], numero=1)
    nomes = nm.fixar(e, [torre], [], [])
    assert torre.numero == 11
    e.numeracao_metalica[0].marcas = [m for m in e.numeracao_metalica[0].marcas if m.classe not in nm.NOMES] + nm.guardar(e, nomes)
    for _ in range(2):
        nomes = nm.fixar(e, [torre], [], [])
        assert torre.numero == 11 and not nomes.avisos()


def test_torre_que_troca_todos_os_pilares_fica_com_o_numero():
    guardada = [mf.MarcaFixa("DETALHE 01", mf.TORRE, "", ["p1", "p2", "v1", "v2"])]
    g = [nm.Grupo(mf.TORRE, None, ["p3", "p4", "v1", "v2"], "")]
    nm._resolver(g, guardada, {1})
    assert g[0].numero == 1 and not g[0].mudou


# --- a tela ---------------------------------------------------------------------------------------------------------------
def test_gerar_detalhamento_diz_que_detalhe_mudou(qapp, numerado):
    from estructo_ui.janelas.gerar_metalica import EscolhaMetalica
    p, e, _h = numerado
    _espessuras(p, e, topo=19.0, simples=12.5)
    texto = EscolhaMetalica(e, md.montar(e, p.criterios), p.criterios_pranchas).aviso_das_marcas.text()
    assert "Reveja os detalhes típicos DET." in texto and "mm" in texto
