"""MF.3: janela da calculadora de elementos finitos: desenho pelo mouse, vínculos, cargas, cálculo, resultados, arquivo."""
from __future__ import annotations

import numpy as np
import pytest

from estructo import unidades as un
from estructo.mef import analise as an
from estructo.mef import exemplos as ex
from estructo.mef import modelo as mo
from estructo_ui.ferramenta_isolada import ATUALIZADO, DESATUALIZADO, FALHA
from estructo_ui.mef import janela as jn
from estructo_ui.mef import vista as vi


@pytest.fixture
def j(qapp):
    w = jn.CalculadoraMEF()
    yield w
    w._salvo = b""
    w.close()
    w.deleteLater()


def _clicar(v: vi.VistaMEF, p, somar: bool = False) -> None:
    x, y = v.na_janela(np.array([p], float))[0]
    v.mover(x, y)
    v.apertar("e", x, y)
    v.soltar(x, y, somar)


def _texto(w, v: float) -> None:
    w.setValue(v)


def test_desenhar_vincular_carregar_e_calcular(j):
    """Viga biapoiada feita só com os gestos da tela: M = q·L²/8 e R = q·L/2, em tf."""
    v = j.vista_plano
    j.usar("barra")
    for p in ((0, 0, 0), (6, 0, 0)):
        _clicar(v, p)
    v.apertar("r", 5, 5)
    v.soltar(5, 5)                                             # larga a sequência
    assert [(b.i, b.j) for b in j.modelo.barras] == [(1, 2)] and j.modelo.ponto(2).xyz == (6.0, 0.0, 0.0)
    j.usar("selecionar")
    j.faixa.setCurrentIndex(jn.VINCULOS)
    _clicar(v, (0, 0, 0))
    assert j.selecao == {("ponto", 1)}
    j.vincular(mo.ARTICULADO)
    _clicar(v, (6, 0, 0))
    j.vincular((False, False, True, False, False, False))
    j.faixa.setCurrentIndex(jn.CARGAS)
    _clicar(v, (2.2, 0, 0))
    assert j.selecao == {("barra", 1)}
    j.pg_cargas.caso.setCurrentText("Permanente")
    _texto(j.pg_cargas.q[2], -2.0)                             # tf/m
    j.pg_cargas._linear()
    assert j.modelo.cargas_barra[0].q[2] == pytest.approx(-2.0 * un.KN_POR_TF)
    j.gerar_combinacoes()
    assert j.calcular() and j.estado.estado == ATUALIZADO and j.faixa.currentIndex() == jn.RESULTADOS
    j.pg_resultados.nome.setCurrentText("Permanente")
    t = dict((nome, linhas) for nome, _c, linhas in j.tabelas("Permanente"))
    assert t["Reações"][0][4] == "6,000" and t["Reações"][-1][0] == "Soma"
    assert t["Esforços nas barras"][0][-1] == "9,000"          # 2·6²/8
    assert v._atores["diagrama"].GetVisibility() and v._atores["diagrama_t"].GetVisibility()
    j.pg_combinacoes._nova()                                   # combinação nova não pede cálculo
    assert j.estado.estado == ATUALIZADO and j.modelo.combinacoes[-1].nome.startswith("Combinação")
    assert j.modelo.combinacoes[-1].nome in j.resultado.nomes()
    j.editar(lambda m: setattr(m.barras[0], "rotula_i", True))
    assert j.estado.estado == DESATUALIZADO


def test_campo_escondido_do_2d_nao_vira_carga(j):
    """O valor digitado em Y no 3D fica no campo escondido do 2D e não pode ir para a carga."""
    j.modelo.nova_barra((0, 0, 0), (6, 0, 0))
    pg = j.pg_cargas
    _texto(pg.q[1], -3.0)
    _texto(pg.q[2], -2.0)
    _texto(pg.f[1], 4.0)
    _texto(pg.f[0], 1.0)
    j.selecao = {("barra", 1), ("ponto", 2)}
    assert j.modelo.tipo == mo.PLANO
    pg._linear()
    pg._pontual()
    assert j.modelo.cargas_barra[-1].q[1] == 0.0 and j.modelo.cargas_barra[-1].q[2] == pytest.approx(-2.0 * un.KN_POR_TF)
    assert j.modelo.cargas_ponto[-1].f[1] == 0.0 and j.modelo.cargas_ponto[-1].f[0] == pytest.approx(un.KN_POR_TF)


def test_area_com_abertura_e_leitura(j):
    v = j.vista_plano
    j.usar("area_ret")
    _clicar(v, (0, 0, 0))
    _clicar(v, (4, 0, 2))
    j.usar("abertura")
    for p in ((1, 0, 0.5), (2, 0, 0.5), (2, 0, 1.5), (1, 0, 1.5), (1, 0, 0.5)):
        _clicar(v, p)
    assert [a.abertura for a in j.modelo.areas] == [False, True]
    j.pg_vinculos.definir_graus(mo.ENGASTE)
    j.usar("vinculo_linha")
    _clicar(v, (0, 0, 0))
    _clicar(v, (0, 0, 2))
    _texto(j.pg_cargas.q[2], -3.0)
    j.usar("carga_linha")
    _clicar(v, (4, 0, 0))
    _clicar(v, (4, 0, 2))
    assert len(j.modelo.vinculos_linha) == len(j.modelo.cargas_linha) == 1
    assert j.ver_malha() and "elementos" in j.pg_malha.resumo.text()
    assert j.calcular()
    lt = v.ler(*v.na_janela(v._xyz_r[j.resultado.malha.quads[7]].mean(axis=0)[None])[0])
    assert lt["area"] == 1 and lt["elemento"] == 7
    j._ler(lt)
    assert "von Mises" in j.pg_resultados.leitura.text()
    assert v.ler(3.0, 3.0) is None                             # fora da peça
    for modo in ("deformada", "principais", "tensoes"):
        j._modo(modo)
    assert v._atores["campo"].GetMapper().GetScalarVisibility() and v._legenda_atores


def test_coordenada_digitada_desfazer_e_refazer(j):
    j.usar("barra")
    assert j.digitar_coordenada("0; 0; 0") and j.digitar_coordenada("@3,5; 2")
    assert j.modelo.ponto(2).xyz == (3.5, 0.0, 2.0)
    assert not j.digitar_coordenada("abc")
    j.desfazer()
    assert not j.modelo.barras
    j.refazer()
    assert len(j.modelo.barras) == 1


def test_selecao_por_janela(j):
    j.abrir_modelo(ex.portico_plano())
    v = j.vista_plano
    a, b = v.na_janela(np.array([(-0.5, 0, 2.5), (5.5, 0, 6.5)], float))
    dentro = v.na_caixa(*a, *b)
    toca = v.na_caixa(b[0], a[1], a[0], b[1])
    assert {k for t, k in dentro if t == "ponto"} == {2, 3, 6, 7} and len([1 for t, _ in dentro if t == "barra"]) == 4
    assert len([1 for t, _ in toca if t == "barra"]) > 4
    j._selecionar(dentro, False)
    j.apagar()
    assert len(j.modelo.barras) == 15 - 4


def test_vista_plana_do_3d_mostra_e_escolhe_so_o_plano(j):
    j.abrir_modelo(ex.nucleo())
    v = j.vista_plano
    assert not j.vista_livre.isHidden() and v._fatia() > 0
    assert v.alvo(*v.na_janela(np.array([(3.0, 2.0, 9.0)]))[0])[0] == "area"
    assert {j.modelo.ponto(k).z for t, k in v.na_caixa(-1e4, -1e4, 1e4, 1e4) if t == "ponto"} == {9.0}
    j.pg_modelagem.plano.setCurrentIndex(1)
    j.pg_modelagem.cota.setValue(0.0)
    assert v.eixo_plano == 1 and {j.modelo.ponto(k).y for t, k in v.na_caixa(-1e4, -1e4, 1e4, 1e4) if t == "ponto"} == {0.0}


def test_replicar_pavimento(j):
    j.abrir_modelo(ex.nucleo())
    areas, barras = len(j.modelo.areas), len(j.modelo.barras)
    j.selecionar_tudo()
    j.copiar_selecao((0, 0, 9.0), 1)
    assert len(j.modelo.areas) == 2 * areas and len(j.modelo.barras) == 2 * barras
    assert j.calcular() and np.abs(j.resultado.equilibrio).max() < 1e-4


def test_todos_os_exemplos_calculam_e_desenham(j):
    for nome, f in ex.EXEMPLOS:
        j._salvo = b""
        j.abrir_modelo(f())
        assert j.calcular(), nome
        assert np.abs(j.resultado.equilibrio).max() <= 1e-6 * max(1.0, np.abs(j.resultado.carga_total).max())
        for n in j.resultado.nomes():
            j.pg_resultados.nome.setCurrentText(n)
        assert j.tabelas(an.ENVOLTORIA_ELU)


def test_modelo_sem_apoio_vira_falha(j):
    j.editar(lambda m: m.nova_barra((0, 0, 0), (3, 0, 0)))
    assert not j.calcular() and j.estado.estado == FALHA and "nenhum apoio" in j.estado.texto.text()


def test_salvar_abrir_csv_e_memorial(j, tmp_path):
    j.abrir_modelo(ex.consolo())
    assert j.salvar(str(tmp_path / "meu.emef")) and not j.mudou_desde_salvo()
    antes = j.modelo.para_texto()
    j.novo()
    assert j.abrir(str(tmp_path / "meu.emef")) and j.modelo.para_texto() == antes
    assert j.calcular()
    csv = j.exportar_csv(str(tmp_path / "t.csv"))
    assert "Reações" in open(csv, encoding="utf-8-sig").read()
    pdf = j.exportar_pdf(str(tmp_path / "m.pdf"))
    assert open(pdf, "rb").read(5) == b"%PDF-"


def test_propriedades(j):
    d = jn.pn.DialogoPropriedades(j.modelo, j)
    d._novo_material()
    d.secoes.acrescentar(["T", "C35", "T", 12.0, 50.0, 60.0, 10.0])
    mats, secs, esps = d.ler()
    assert mats[-1].nome == "C35" and secs[-1].medidas == pytest.approx({"bw": 0.12, "h": 0.5, "bf": 0.6, "hf": 0.1})
    j.aplicar_propriedades(mats, secs, esps)
    assert j.pg_modelagem.secao.findText("T") >= 0
    d.espessuras.item(0, 2).setText("0")
    with pytest.raises(ValueError, match="positiva"):
        d.ler()


def test_movimento_do_mouse_junta_os_desenhos(j, qapp):
    """Cem movimentos no mesmo ciclo de eventos: um desenho só."""
    j.abrir_modelo(ex.nucleo())
    qapp.processEvents()
    v = j.vista_livre
    n = v.desenhos
    v.apertar("e", 400, 300)
    for k in range(100):
        v.mover(400 + k, 300)
    v.soltar(500, 300)
    qapp.processEvents()
    assert v.desenhos - n <= 2


def test_renomear_propriedades_nao_troca_de_ninguem(j):
    j.abrir_modelo(ex.portico_plano())
    d = jn.pn.DialogoPropriedades(j.modelo, j)
    antes = {b.id: j.modelo.secao(b.secao).medidas for b in j.modelo.barras}
    mat = j.modelo.secoes[0].material
    linha = next(r for r in range(d.materiais.rowCount()) if d.materiais.item(r, 0).text() == mat)
    d.materiais.item(linha, 0).setText("Outro")
    d.materiais.item(linha, 0).setText("Outro 2")
    d.secoes.item(0, 0).setText("Renomeada")
    d.secoes.acrescentar(["Nova", "Outro 2", "retangular", 20.0, 40.0, 0.0, 0.0])
    j.aplicar_propriedades(*d.ler(), d.trocas())
    assert {b.id: j.modelo.secao(b.secao).medidas for b in j.modelo.barras} == antes
    assert j.modelo.secoes[0].material == "Outro 2" and j.modelo.secoes[0].nome == "Renomeada"
    d = jn.pn.DialogoPropriedades(j.modelo, j)
    d.secoes.selectRow(0)
    d.secoes.setCurrentCell(0, 0)
    d.secoes.remover_atual()
    with pytest.raises(ValueError, match="em uso"):
        d.ler()


def test_leitura_acompanha_a_combinacao_e_some_no_recalculo(j):
    j.abrir_modelo(ex.viga_parede())
    j.calcular()
    j._ler({"no": 40, "elemento": 0, "area": 1, "xyz": (0.0, 0.0, 0.0)})
    antes = j.pg_resultados.leitura.text()
    j.pg_resultados.nome.setCurrentText("Permanente")
    assert "Permanente" in j.pg_resultados.leitura.text() and j.pg_resultados.leitura.text() != antes
    j.calcular()
    assert "Clique numa área" in j.pg_resultados.leitura.text()


def test_resultado_velho_nao_se_exporta_nem_se_recombina(j, tmp_path):
    j.abrir_modelo(ex.viga_biapoiada())
    j.calcular()
    fatores = j.resultado.fatores("ELU 1").tolist()
    t = j.pg_cargas.casos
    t.item(1, 0).setText("G")                                  # as combinações da norma acompanham o caso
    assert j.modelo.casos[1].nome == "G" and j.modelo.combinacoes[0].fatores["G"] == 1.4
    j.pg_combinacoes._nova()
    assert j.estado.estado == DESATUALIZADO and j.resultado.fatores("ELU 1").tolist() == fatores
    assert j.exportar_csv(str(tmp_path / "x.csv")) is None and not (tmp_path / "x.csv").exists()
    t.item(1, 0).setText("ELU 1")                              # nome de combinação: volta ao que era
    assert t.item(1, 0).text() == "G" and j.modelo.casos[1].nome == "G"
    t.item(1, 3).setText("1,x")
    assert t.item(1, 3).text() != "1,x"


def test_calcular_usa_o_tamanho_ainda_em_edicao(j):
    j.abrir_modelo(ex.viga_parede())
    j.pg_malha.tamanho.setValue(0.5)
    assert j.calcular() and j.resultado.modelo.malha.tamanho == 0.5 and j.estado.estado == ATUALIZADO


def test_armaduras_e_carga_ultima(j, tmp_path):
    """Desenhar o aço, armar a área pela lateral, editar na tabela e calcular a carga última na aba dela."""
    from estructo.mef import exemplos_csfm as xc
    m = xc.consolo_duplo("S1")
    n = len(m.armaduras)
    j.abrir_modelo(m)
    j.faixa.setCurrentIndex(jn.ARMADURAS)
    j.usar("armadura")
    _clicar(j.vista_plano, (0.3, 0, 0.5))
    _clicar(j.vista_plano, (0.9, 0, 0.5))
    a = j.modelo.armaduras[-1]
    assert len(j.modelo.armaduras) == n + 1 and a.phi == 16.0 and a.n == 2
    pg = j.pg_armaduras
    pg.tabela.item(n, 1).setText("12,5")
    assert j.modelo.armaduras[-1].phi == 12.5
    pg.tabela.item(n, 1).setText("-3")                         # recusada: volta o que estava
    assert j.modelo.armaduras[-1].phi == 12.5
    pg.tabela.selectRow(n)
    pg.remover()
    assert len(j.modelo.armaduras) == n
    j.usar("selecionar")
    pg.armar_areas()
    assert len(j.modelo.armaduras) > n
    j.desfazer()
    assert len(j.modelo.armaduras) == n

    j.faixa.setCurrentIndex(jn.ULTIMA)
    assert j.calcular() and j.estado_ultima.estado == ATUALIZADO and j.resultado is None
    u = j.pg_ultima
    assert j.armado.fator > 4 and u.passo.value() == u.passo.maximum() == len(j.armado.fatores) - 1
    for g in ("sc3", "aco", "uso", "e1", "bielas"):
        j._modo_ultima(g)
    u.na_combinacao()
    assert j._passo.k == j.armado.estado_da_combinacao()
    j._ler(j.vista_plano.ler(*j.vista_plano.na_janela(np.array([(0.6, 0, 0.3)]))[0]))
    assert "kc2" in u.leitura.text()
    assert j.exportar_csv(str(tmp_path / "u.csv")) and "Armaduras" in (tmp_path / "u.csv").read_text("utf-8-sig")
    assert j.exportar_pdf(str(tmp_path / "u.pdf")) and (tmp_path / "u.pdf").stat().st_size > 5000
    j.editar(lambda m: m.armaduras.pop())
    assert j.estado_ultima.estado == DESATUALIZADO and "resiste" not in u.resumo.text()
    # Delete com a linha da tabela escolhida tira a barra, não a área da seleção
    j.faixa.setCurrentIndex(jn.ARMADURAS)
    j._selecionar({("area", 1)}, False)
    pg.tabela.selectRow(0)
    areas, barras = len(j.modelo.areas), len(j.modelo.armaduras)
    j.apagar()
    assert (len(j.modelo.areas), len(j.modelo.armaduras)) == (areas, barras - 1)
    # outro modelo: nada do resultado anterior fica à vista
    j._salvo = b""
    j.abrir_modelo(ex.viga_parede())
    j.calcular()
    j.alternar_tabelas()
    j.faixa.setCurrentIndex(jn.ULTIMA)
    assert j.armado is None and "resiste" not in u.resumo.text() and not u.curva.x and j.abas_tabelas.isHidden()


def test_carga_ultima_pede_armaduras_e_some_fora_do_plano(j):
    j.abrir_modelo(ex.consolo())
    assert not j.calcular_ultima() and j.estado_ultima.estado == FALHA
    j.abrir_modelo(ex.laje())
    assert not j.faixa.isTabVisible(jn.ARMADURAS) and not j.faixa.isTabVisible(jn.ULTIMA)


# ------------------------------------------------------------------ MF.9: sólidos, água, P-Δ e modos
def test_bloco_solido_extrudado_apoiado_e_carregado_na_tela(j):
    """Cubo de 1 m feito com os gestos da tela, preso na base e com 10 tf/m² no topo: 10 tf de reação além do peso."""
    v3 = j.vista_livre
    j.pg_modelagem.tipo.setCurrentIndex(j.pg_modelagem.tipo.findData(mo.ESPACIAL))
    j.usar("area_ret")
    for p in ((0, 0, 0), (1, 1, 0)):
        _clicar(j.vista_plano, p)
    j.usar("selecionar")
    _clicar(j.vista_plano, (0.4, 0.3, 0))
    assert j.selecao == {("area", 1)}
    j.extrudar_selecao(1.0)
    assert not j.modelo.areas and [s.altura for s in j.modelo.solidos] == [1.0] and j.selecao == {("solido", 1)}
    j.faixa.setCurrentIndex(jn.VINCULOS)
    j._selecionar(set(), False)
    j.pg_modelagem.cota.setValue(0.0)
    _clicar(j.vista_plano, (0.4, 0.3, 0))                       # na aba dos apoios, o clique pega a face
    assert j.selecao == {("face", (1, mo.BASE))}
    j.vincular(mo.ARTICULADO)
    assert [(f.solido, f.face, f.gl) for f in j.modelo.vinculos_face] == [(1, mo.BASE, (True, True, True))]
    j.faixa.setCurrentIndex(jn.CARGAS)
    v3.enquadrar()
    _clicar(v3, (0.4, 0.3, 1.0))
    assert j.selecao == {("face", (1, mo.TOPO))}
    j.pg_cargas.caso.setCurrentText("Permanente")
    _texto(j.pg_cargas.p[2], -10.0)
    j.pg_cargas._superficie()
    assert [(c.solido, c.face) for c in j.modelo.cargas_face] == [(1, mo.TOPO)]
    j.modelo.malha.tamanho = 0.25
    j.pg_malha.atualizar()
    assert j.ver_malha() and "64 elementos sólidos" in j.pg_malha.resumo.text()
    assert j.calcular(), j.estado.texto.text()
    pg = j.pg_resultados
    pg.nome.setCurrentText("Permanente")
    t = dict((nome, linhas) for nome, _c, linhas in j.tabelas("Permanente"))
    assert t["Reações"][-1][5] == "10,000" and {x[0] for x in t["Tensões nos sólidos"]} == {"S1"}
    assert [pg.grandeza.itemData(k) for k in range(3)] == ["sx", "sy", "sz"]
    inteiro = len(j.com_corte(j.resultado).quads)
    pg.eixo_corte.setCurrentIndex(pg.eixo_corte.findData(0))
    cortado = j.com_corte(j.resultado)
    assert len(cortado.malha.hexas) == 32 and len(cortado.quads) == inteiro * 4 // 6
    lt = v3.ler(*v3.na_janela(v3._xyz_r[cortado.malha.pele_quads[0]].mean(axis=0)[None])[0])
    j._ler(lt)
    assert "Sólido 1" in pg.leitura.text() and "SZZ" in pg.leitura.text()
    j.faixa.setCurrentIndex(jn.MODELAGEM)
    j._selecionar({("solido", 1)}, False)
    j.copiar_selecao((2.0, 0, 0), 1, True, True)
    assert len(j.modelo.solidos) == len(j.modelo.vinculos_face) == len(j.modelo.cargas_face) == 2
    j._selecionar({("solido", 2)}, False)
    j.apagar()
    assert [s.id for s in j.modelo.solidos] == [1] and len(j.modelo.vinculos_face) == 1


def test_selecao_de_face_some_com_a_aba_e_o_apoio_se_remove(j):
    j.abrir_modelo(ex.bloco_estacas())
    j.faixa.setCurrentIndex(jn.VINCULOS)
    j._selecionar({("face", (3, mo.TOPO)), ("face", (4, mo.TOPO))}, False)
    _texto(j.pg_vinculos.kv, 5000.0)
    j.pg_vinculos._aplicar_kv()
    assert [f.mola for f in j.modelo.vinculos_face[:2]] == pytest.approx([5000.0 * un.KN_POR_TF] * 2)
    j.liberar()
    assert [f.solido for f in j.modelo.vinculos_face] == [5, 6]
    j.pg_vinculos.lista.selectRow(1)
    j.pg_vinculos._remover()
    assert [f.solido for f in j.modelo.vinculos_face] == [5]
    j.faixa.setCurrentIndex(jn.MALHA)
    assert not j.selecao


def test_extrusao_recusada_deixa_o_modelo_como_estava(j):
    j.abrir_modelo(ex.nucleo())
    antes = j.modelo.para_texto()
    j._selecionar({("area", 1)}, False)
    j.extrudar_selecao(0.0)
    assert j.modelo.para_texto() == antes


def test_agua_na_linha_e_nas_areas(j):
    """Parede de 3 m com água até o topo: γ·h²/2 por metro na base; clicada de baixo para cima, empurra para a direita."""
    b = None

    def montar(m):
        nonlocal b
        b = m.nova_barra((0, 0, 0), (0, 0, 3))
        m.ponto(b.i).vinculo = mo.ENGASTE
    j.editar(montar)
    j.faixa.setCurrentIndex(jn.CARGAS)
    j.pg_cargas.caso.setCurrentText("Variável")
    j.usar("agua_linha")
    for p in ((0, 0, 0), (0, 0, 3)):
        _clicar(j.vista_plano, p)
    assert [(h.a, h.b, h.nivel) for h in j.modelo.hidrostaticas] == [(b.i, b.j, 3.0)]
    assert j.vista_plano._atores["cargas"].GetVisibility()
    assert j.calcular()
    k = j.resultado.casos.index("Variável")
    assert j.resultado.carga_total[0, k] == pytest.approx(ler_gama(j) * 3 ** 2 / 2, rel=1e-6)
    j.pg_cargas._limpar_linhas()
    assert not j.modelo.hidrostaticas
    j.abrir_modelo(ex.reservatorio())
    j.pg_cargas.caso.setCurrentText("Água")
    j._selecionar({("area", 2)}, False)
    j.pg_cargas._limpar()
    assert {h.area for h in j.modelo.hidrostaticas} == {1, 3, 4, 5}
    j.pg_cargas._agua()
    assert {h.area for h in j.modelo.hidrostaticas} == {1, 2, 3, 4, 5}


def ler_gama(j) -> float:
    return j.modelo.hidrostaticas[0].gama


def test_p_delta_pede_calculo_por_combinacao(j):
    j.abrir_modelo(ex.pilar_esbelto())
    assert j.pg_modelagem.p_delta.isChecked() and j.calcular() and "P-Δ" in j.estado.texto.text()
    t = dict((nome, linhas) for nome, _c, linhas in j.tabelas("ELU 1"))
    assert len(t["Segunda ordem (P-Δ)"]) == len(j.modelo.combinacoes)
    j.pg_combinacoes._nova()                                   # sem superposição, a combinação nova pede cálculo
    assert j.estado.estado == DESATUALIZADO and "novo cálculo" in j.pg_combinacoes.nota.text()
    j.redesenhar()
    j.pg_modelagem.p_delta.setChecked(False)
    assert j.calcular() and not j.resultado.amplificacao


def test_modos_de_vibracao_na_tela(j, tmp_path):
    j.abrir_modelo(ex.nucleo())
    assert j.calcular()
    j.faixa.setCurrentIndex(jn.VIBRACAO)
    assert j.calcular() and j.modal is not None and j.estado_modos.estado == ATUALIZADO
    pg = j.pg_vibracao
    assert pg.lista.rowCount() == 12 and pg.modo() == "Modo 1"
    pg.lista.selectRow(2)
    assert pg.modo() == "Modo 3" and j.vista_livre._atores["campo"].GetVisibility()
    pg.animar.setChecked(True)
    assert pg._relogio.isActive()
    j.faixa.setCurrentIndex(jn.CARGAS)
    assert not pg._relogio.isActive()
    j.faixa.setCurrentIndex(jn.VIBRACAO)
    assert "Modos de vibração" in open(j.exportar_csv(str(tmp_path / "t.csv")), encoding="utf-8-sig").read()
    assert open(j.exportar_pdf(str(tmp_path / "m.pdf")), "rb").read(5) == b"%PDF-"
    f1 = j.modal.frequencias[0]
    pg.fatores["Variável"].setValue(1.0)
    pg._fator_mudou()                                          # a massa é só dos modos
    assert j.estado_modos.estado == DESATUALIZADO and j.estado.estado == ATUALIZADO
    assert j.calcular_modos() and j.modal.frequencias[0] < f1


def test_material_renomeado_acompanha_no_solido(j):
    from estructo_ui.mef import paineis as pn
    j.abrir_modelo(ex.bloco_estacas())
    nome = j.modelo.solidos[0].material
    d = pn.DialogoPropriedades(j.modelo, j)
    linha = next(r for r in range(d.materiais.rowCount()) if d.materiais.item(r, 0).text() == nome)
    for novo in ("C30 a", "C30 do bloco"):                     # duas trocas seguidas
        d.materiais.item(linha, 0).setText(novo)
    j.aplicar_propriedades(*d.ler(), d.trocas())
    assert {s.material for s in j.modelo.solidos} == {"C30 do bloco"}
    d.materiais.removeRow(linha)
    with pytest.raises(ValueError):
        d.ler()
    d.deleteLater()


def test_coordenada_que_entorta_o_solido_e_recusada_na_tela(j):
    j.abrir_modelo(ex.bloco_estacas())
    antes = j.modelo.para_texto()
    base = j.modelo.solidos[0].pontos[0]
    j._selecionar({("ponto", base)}, False)
    w = type("Campo", (), {"value": lambda s: 0.2, "setValue": lambda s, v: None})()
    j.pg_modelagem._mover(base, "z", w)
    assert j.modelo.para_texto() == antes and "plano" in j.cursor_lb.text()
    j.modelo.ponto(base).z = 0.2                               # arquivo com a base torta: desenha, numera e apaga
    j.numeros["areas"].setChecked(True)
    j._selecionar({("solido", s.id) for s in j.modelo.solidos}, False)
    j.apagar()
    assert not j.modelo.solidos


def test_leitura_do_no_certo_com_dois_materiais(j):
    m = ex.bloco_estacas()
    m.materiais.append(mo.concreto(50))
    m.solidos[1].material = m.materiais[-1].nome
    j.abrir_modelo(m)
    assert j.calcular()
    v = j.vista_livre
    q = j.resultado.malha.pele_quads
    k = int(np.argmax(v._xyz_r[q].mean(axis=1)[:, 2]))            # uma face do topo do pilar
    lt = v.ler(*v.na_janela(v._xyz_r[q[k]].mean(axis=0)[None])[0])
    assert np.allclose(j.resultado.malha.nos[j.resultado.no[lt["no"]]], lt["xyz"])


def test_arquivo_de_antes_do_arrancamento_abre_sem_ele():
    import json
    d = json.loads(ex.consolo().para_texto())
    del d["modelo"]["armado"]["arrancamento"]
    assert not mo.Modelo.de_texto(json.dumps(d)).armado.arrancamento
    assert mo.Modelo.de_texto(ex.consolo().para_texto()).armado.arrancamento
