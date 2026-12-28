"""AS.3: biblioteca de ligações do escritório, para reaproveitar o detalhe em outras obras (pedido do Eng. Rodrigo de 25/12/2026).

As medidas esperadas são as que se deram ao guardar: a obra nova tem de repetir a mesma chapa e os mesmos furos, sem esforço nem resultado da antiga.
Perfis do galpão de teste: pilares HP 250 × 62,0, vigas V1 e V2 W 310 × 38,7 e V3 W 200 × 15,0 apoiada em viga.
"""
from __future__ import annotations

import copy
import json

import pytest
from test_ligacoes_do_projeto_met29 import carregar, dimensionada, do_projeto, entrada, importar, na_mesa
from test_ligacoes_do_projeto_met29 import galpao as girado
from test_macros_de_ligacao_met28 import chapa, fazer, galpao, lados

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_tipos as lt
from estructo.aco.ligacao_mef import LigacaoInvalida
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_da_biblioteca as lb
from estructo.modelo import biblioteca_ligacoes as bl
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo.arquivo_provisorio import ArquivoInvalido

HP, W310, W200 = "HP 250 × 62,0", "W 310 × 38,7", "W 200 × 15,0"


def detalhe(nome="A", tipo=lgm.BASE, no="base", perfis=(HP,), **mais) -> bl.DetalheGuardado:
    return bl.DetalheGuardado(nome, tipo, no, list(perfis), parametros=mais.pop("parametros", {"espessura": 31.5}), **mais)


# --- o arquivo --------------------------------------------------------------------------------------------------------
def test_o_arquivo_vai_e_volta_e_a_ordem_se_muda(tmp_path):
    caminho = tmp_path / "pasta nova" / bl.NOME_ARQUIVO
    assert bl.abrir(caminho).detalhes == []
    a, b, c = (detalhe(n) for n in "ABC")
    for d in (a, b, c):
        bl.mudar(caminho, lambda x, d=d: bl.guardar(x, d))
    assert [d.nome for d in bl.abrir(caminho).detalhes] == ["A", "B", "C"] and bl.abrir(caminho).detalhes[0] == a
    bl.mudar(caminho, lambda x: bl.mover(x, c.id, -1))
    bl.mudar(caminho, lambda x: bl.mover(x, a.id, -1))                                     # já é a primeira
    assert [d.nome for d in bl.abrir(caminho).detalhes] == ["A", "C", "B"]
    bl.mudar(caminho, lambda x: bl.guardar(x, detalhe("c", nota="nova")))                  # mesmo nome e tipo: no lugar da que havia
    bl.mudar(caminho, lambda x: bl.apagar(x, {b.id}))
    lida = bl.abrir(caminho).detalhes
    assert [(d.nome, d.nota) for d in lida] == [("A", ""), ("c", "nova")]
    bl.mudar(caminho, lambda x: bl.guardar(x, copy.deepcopy(lida[1])))                     # o mesmo id se atualiza
    assert len(bl.abrir(caminho).detalhes) == 2 and list(caminho.parent.iterdir()) == [caminho]


@pytest.mark.parametrize("texto", ["{", "[]", '{"formato": "outro", "detalhes": []}',
                                   json.dumps({"formato": bl.FORMATO, "versao_formato": 99, "detalhes": []}),
                                   json.dumps({"formato": bl.FORMATO, "versao_formato": 1, "detalhes": [{"campo": 1}]})])
def test_o_arquivo_que_nao_se_entende_nao_se_grava_por_cima(tmp_path, texto):
    caminho = tmp_path / bl.NOME_ARQUIVO
    caminho.write_text(texto, encoding="utf-8")
    with pytest.raises(ArquivoInvalido):
        bl.mudar(caminho, lambda b: bl.guardar(b, detalhe()))
    assert caminho.read_text(encoding="utf-8") == texto


def test_o_arquivo_fica_fora_do_repositorio():
    import subprocess
    from pathlib import Path
    raiz = Path(__file__).resolve().parents[1]
    r = subprocess.run(["git", "check-ignore", "-q", f"qualquer/{bl.NOME_ARQUIVO}"], cwd=raiz)
    assert r.returncode in (0, 128)                                                        # 128: cópia sem o git


# --- que detalhe serve ------------------------------------------------------------------------------------------------
def test_perfis_exatos_antes_dos_gerais_e_depois_a_ordem_da_lista():
    geral = detalhe("Geral", lgm.TOPO, "mesa", ("", HP))
    um, dois = (detalhe(n, lgm.TOPO, "mesa", (W310, HP)) for n in ("Um", "Dois"))
    b = bl.Biblioteca([geral, um, dois, detalhe("Alma", lgm.TOPO, "alma", (W310, HP)), detalhe("Outro", lgm.TOPO, "mesa", (W200, HP))])
    assert [d.nome for d in b.servem(lgm.TOPO, bl.Encontro("mesa", (W310, HP)))] == ["Um", "Dois", "Geral"]
    assert [d.nome for d in b.servem(lgm.TOPO, bl.Encontro("mesa", ("W 410 × 60,0", HP)))] == ["Geral"]
    assert [d.nome for d in b.servem(lgm.TOPO, bl.Encontro("alma", (W310, HP)))] == ["Alma"]
    assert not b.servem(lgm.SIMPLES, bl.Encontro("mesa", (W310, HP))) and not b.calculados(bl.Encontro("mesa", (W310, HP)))


def test_emenda_e_no_nao_dependem_da_ordem_das_pecas():
    e = detalhe("E", lgm.TALAS, "emenda", (W310, W200))
    assert bl.serve(e, bl.Encontro("emenda", (W200, W310))) and not bl.serve(e, bl.Encontro("emenda", (W310, W310)))
    n = detalhe("N", lgm.NO, "", (HP, "L1", "L2", "L1"))
    assert bl.serve(n, bl.Encontro("", (HP, "L1", "L1", "L2"))) and not bl.serve(n, bl.Encontro("", (HP, "L1", "L2", "L2")))
    assert not bl.serve(n, bl.Encontro("", ("L1", HP, "L1", "L2")))                         # o apoio é o primeiro


def test_o_recorte_guardado_so_serve_na_mesma_altura():
    solto = detalhe("S", lgm.SIMPLES, "viga", (W200, W310), parametros={"espessura": 8.0, "recorte_cima": None})
    fixo = detalhe("F", lgm.SIMPLES, "viga", (W200, W310), parametros={"recorte_cima": 30.0}, desnivel=0.0)
    assert bl.serve(solto, bl.Encontro("viga", (W200, W310), 100.0))
    assert bl.serve(fixo, bl.Encontro("viga", (W200, W310), 3.0)) and not bl.serve(fixo, bl.Encontro("viga", (W200, W310), 100.0))


def test_sem_linha_na_biblioteca_a_placa_de_base_do_padrao_nasce_valida():
    """No Advance Steel o padrão usado sem linha na biblioteca pôs chumbador fora da chapa (teste de 25/12/2026). Aqui, em todos os perfis de pilar, o
    centro do chumbador fica a 1,5 d ou mais das bordas da chapa."""
    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import barras_de_aco as ba
    from estructo.modelo import perfis_metalicos as pf
    g = galpao()
    for nome in (n for n, p in pf.catalogo().items() if p.familia not in ba.SO_DE_BARRA):               # os que o pilar aceita
        for t in g.p1.lances:
            t.perfil = nome
        [x] = gl.candidatas(g.e, lgm.BASE, [g.p1.id])
        f = gl.gerar(g.e, x)
        c, cb = f.chapas["CH"], f.parafusos["CB"]
        meia = [max(q[k] for q in c.contorno) for k in (0, 1)]
        assert cb.diametro == '1"' and len(cb.lugares) >= 2, nome
        for q in cb.lugares:
            r = [q[k] - c.origem[k] for k in range(3)]
            no_plano = [abs(sum(a * b for a, b in zip(r, eixo))) for eixo in (c.u, c.v)]
            assert all(1000 * (m - y) >= 1.5 * 25.4 for m, y in zip(meia, no_plano)), nome


# --- da macro para outra obra -----------------------------------------------------------------------------------------
@pytest.mark.parametrize("tipo, pecas, no, perfis", [
    (lgm.BASE, ("p1",), "base", [HP]), (lgm.SIMPLES, ("v1", "p1"), "alma", [W310, HP]), (lgm.SIMPLES, ("v3", "v1"), "viga", [W200, W310]),
    (lgm.TALAS, ("v1",), "emenda", [W310, W310]), (lgm.ENRIJECEDORES, ("v1",), "", [W310]), (lgm.NO, ("p1", "d1"), "", [HP, 'L 2" × 1/4"'])])
def test_guardar_e_repetir_em_outra_obra(tmp_path, tipo, pecas, no, perfis):
    g = galpao()
    [x] = fazer(g, tipo, *(getattr(g, p) for p in pecas))
    d = lb.da_macro(g.e, x, "Obra antiga")
    assert (d.tipo, d.no, d.perfis, d.obra, d.entrada) == (tipo, no, perfis, "Obra antiga", {}) and d.vista["contorno"] and d.nome
    assert "posicao" not in d.parametros
    caminho = tmp_path / bl.NOME_ARQUIVO
    bl.mudar(caminho, lambda b: bl.guardar(b, d))
    nova = galpao()                                                                         # outros ids, mesmos perfis
    [y] = fazer(nova, tipo, *(getattr(nova, p) for p in pecas))
    lugar = lb.encontro_da_macro(nova.e, y)
    [achado] = bl.abrir(caminho).servem(tipo, lugar)
    assert achado == d and lb.na_macro(achado, y.parametros) == lgm.conferir(tipo, x.parametros)


def test_o_topo_das_vigas_no_mesmo_nivel_e_desnivel_zero():
    g = galpao()
    [x] = fazer(g, lgm.SIMPLES, g.v3, g.v1)
    assert lb.encontro_da_macro(g.e, x).desnivel == pytest.approx(0.0, abs=0.5)


def test_a_viga_rebaixada_tem_o_desnivel_do_rebaixo():
    from estructo.modelo import elementos as el
    g = galpao()
    g.mez.vigas.append(el.Viga(nome="V9", pontos=[(4.0, 0.0), (4.0, 5.0)], perfil=W200, dfs=0.05))              # m, para baixo
    [x] = fazer(g, lgm.SIMPLES, g.mez.vigas[-1], g.v1)
    assert lb.encontro_da_macro(g.e, x).desnivel == pytest.approx(50.0, abs=0.5)


def test_a_posicao_na_peca_e_do_lugar():
    g = galpao()
    [x] = fazer(g, lgm.ENRIJECEDORES, g.v1, posicao=1500.0, espessura=12.5)
    d = lb.da_macro(g.e, x)
    v = lb.na_macro(d, {"posicao": 700.0})
    assert v["posicao"] == 700.0 and v["espessura"] == 12.5


# --- da ligação dimensionada ------------------------------------------------------------------------------------------
def calculada(g):
    p = entrada(lt.TOPO, t_chapa=22.4)
    p.furos.d = 15.9
    return dimensionada(g, p, na_mesa(g)[:2])


def test_o_detalhe_calculado_vai_sem_esforcos_nem_resultado():
    g = girado()
    x = calculada(g)
    d = lb.da_ligacao(g.e, x, "Obra")
    assert d.tipo == lgm.TOPO and d.perfis == [W310, HP] and d.no == "mesa"
    assert d.entrada["t_chapa"] == 22.4 and d.parametros["espessura"] == 22.4 and d.parametros["diametro"] == '5/8"'
    texto = json.dumps([d.entrada, d.parametros])
    assert not set(d.entrada) & {"casos", "viga", "pilar", "outra", "fck", "vao", "limite"} and "ELU" not in texto and "aproveitamento" not in texto


def test_o_detalhe_calculado_em_outra_obra_pede_calculo_novo():
    g, nova = girado(), girado()
    d = lb.da_ligacao(g.e, calculada(g))
    x = dimensionada(nova, entrada(lt.TOPO, casos={"ELU 7": (0.0, 0.0, -80.0, 0.0, 55.0, 0.0)}), na_mesa(nova)[:1])
    assert il.situacao(nova.e, x).nome == il.PRONTA
    y = lb.com_detalhe(x, d)
    assert y.entrada["t_chapa"] == 22.4 and y.entrada["furos"]["d"] == 15.9 and y.entrada["casos"] == {"ELU 7": [0.0, 0.0, -80.0, 0.0, 55.0, 0.0]}
    assert (y.id, y.nome, y.origem) == (x.id, x.nome, x.origem) and il.situacao(nova.e, y).nome == il.A_DIMENSIONAR
    assert lb.com_detalhe(y, d).entrada == y.entrada                                        # de novo não muda nada
    y.resultado = {"ok": True, "aproveitamento": 0.5, "assinatura": lgp.assinatura(y.entrada)}
    nova.h.executar(lgp.guardar(nova.e, y))
    importar(nova)
    [m] = nova.e.ligacoes_metalicas
    assert chapa(nova, m, "CH").espessura == 22.4 and lados(chapa(nova, m, "CH"))[0] == d.parametros["largura"]


def test_a_viga_do_outro_lado_leva_o_mesmo_detalhe_e_os_esforcos_dela():
    g = girado()
    d = lb.da_ligacao(g.e, calculada(g))
    x = dimensionada(g, entrada(lt.TOPO), na_mesa(g)[2:3])
    gd.por_a_outra(x.entrada, {"ELU 1": (0.0, 0.0, -20.0, 0.0, 10.0, 0.0)})
    y = lb.com_detalhe(x, d)
    assert y.entrada["outra"]["t_chapa"] == 22.4 and y.entrada["outra"]["casos"] == {"ELU 1": [0.0, 0.0, -20.0, 0.0, 10.0, 0.0]}


def test_a_fundacao_e_da_obra():
    g = girado()
    p = lt.sugerir(lt.BASE, None, gd.barra("Pilar", HP, "ASTM A572 Gr. 50"))
    p.casos, p.t_chapa, p.fck = {"ELU 1": (-300.0, 0.0, -30.0, 0.0, 60.0, 0.0)}, 31.5, 40.0
    x = dimensionada(g, p, [(g.e.pilares[0].id,)])
    d = lb.da_ligacao(g.e, x)
    outra = copy.deepcopy(x)
    outra.entrada["fck"], outra.entrada["t_chapa"] = 20.0, 19.0
    y = lb.com_detalhe(outra, d)
    assert y.entrada["fck"] == 20.0 and y.entrada["t_chapa"] == 31.5


def test_a_macro_de_uma_ligacao_calculada_guarda_tambem_o_calculo():
    g = girado()
    calculada(g)
    importar(g)
    m = g.e.ligacoes_metalicas[0]
    assert lb.da_macro(g.e, m).entrada["t_chapa"] == 22.4
    y = copy.deepcopy(m)
    y.parametros["espessura"] = 25.0
    g.h.executar(lgm.lancar(g.e, y))                                                        # mudada à mão, já não é a calculada
    d = lb.da_macro(g.e, g.e.ligacoes_metalicas[0])
    assert d.entrada == {} and d.parametros["espessura"] == 25.0


@pytest.mark.parametrize("tipo, no", [(lgm.JOELHO, lgp.JOELHO), (lgm.CUMEEIRA, lgp.CUMEEIRA)])
@pytest.mark.parametrize("variavel", [False, True])
def test_o_portico_de_outra_inclinacao(tipo, no, variavel):
    """A cobertura da obra nova sobe 1,5 m em 10 m, e não 1 m: 8,53° no lugar de 5,71°. O detalhe é o mesmo; a inclinação é a dela."""
    from test_joelho_calculado_as4i import aceita, partida
    from test_joelho_e_cumeeira_as4h import COLUNA, VIGA, portico
    fazer_portico = (lambda: portico(COLUNA, VIGA, por_fora=True)) if variavel else portico
    g, nova = fazer_portico(), fazer_portico()
    d = lb.da_ligacao(g.e, aceita(g, partida(g, no, t_chapa=22.4), no))
    assert d.tipo == tipo and d.no == no and d.parametros["espessura"] == 22.4
    if not variavel:
        for v in (nova.V1, nova.V2):
            v.fim = (*v.fim[:2], 7.5)
    x = aceita(nova, partida(nova, no), no)
    y = lb.com_detalhe(x, d)
    assert y.entrada["t_chapa"] == 22.4 and il.situacao(nova.e, y).nome == il.A_DIMENSIONAR
    assert abs(y.entrada["portico"]["angulo"]) == pytest.approx(5.71 if variavel else 8.53, abs=0.01)
    assert (y.entrada["portico"]["angulo"], y.entrada["portico"]["angulo_outro"]) == (x.entrada["portico"]["angulo"], x.entrada["portico"]["angulo_outro"])
    pecas = [nova.V1, nova.C1] if no == lgp.JOELHO else [nova.V1, nova.V2]
    [m] = fazer(nova, tipo, *pecas)                          # e a macro do 3D acha o mesmo detalhe
    assert bl.Biblioteca([d]).servem(tipo, lb.encontro_da_macro(nova.e, m)) == [d]


def test_o_pilar_que_segue_acima_da_viga_e_da_obra():
    from test_joelho_calculado_as4i import aceita, partida
    from test_joelho_e_cumeeira_as4h import portico
    g = portico()
    d = lb.da_ligacao(g.e, aceita(g, partida(g)))
    x = aceita(g, partida(g))
    x.entrada["portico"]["fim"] = "continua"
    assert d.entrada["portico"]["fim"] != "continua" and lb.com_detalhe(x, d).entrada["portico"]["fim"] == "continua"


def test_so_entra_sozinho_o_da_mesma_rigidez():
    g = girado()
    x = calculada(g)
    b = bl.Biblioteca([lb.da_ligacao(g.e, x)])
    rotulada = dimensionada(g, entrada(lt.CHAPA_SIMPLES), na_mesa(g)[3:4])
    assert lb.pela_biblioteca(b, rotulada) == (rotulada, "")
    assert lb.com_detalhe(rotulada, b.detalhes[0]).entrada["tipo"] == lt.TOPO               # escolhido pelo engenheiro, pode
    soldada = dimensionada(g, entrada(lt.SOLDADA), na_mesa(g)[4:5])
    y, nome = lb.pela_biblioteca(b, soldada)
    assert y.entrada["tipo"] == lt.TOPO and nome == b.detalhes[0].nome


def test_detalhe_que_nao_se_monta_nao_entra():
    g = girado()
    x = calculada(g)
    ruim = lb.da_ligacao(g.e, x)
    ruim.entrada["aco_chapa"] = "Aço que não existe"
    assert lb.pela_biblioteca(bl.Biblioteca([ruim]), x) == (x, "")
    outro = lb.da_ligacao(g.e, x)
    outro.perfis = [W200, HP]
    with pytest.raises(LigacaoInvalida, match="não é para os perfis"):
        lb.com_detalhe(x, outro)


# --- as telas ---------------------------------------------------------------------------------------------------------
@pytest.fixture
def abrir(qtbot, tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings

    from estructo_ui.biblioteca_ligacoes_tela import VARIAVEL
    from estructo_ui.janela_principal import JanelaPrincipal
    monkeypatch.setenv(VARIAVEL, str(tmp_path / bl.NOME_ARQUIVO))
    janelas = []

    def feito(g):
        j = JanelaPrincipal(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
        qtbot.addWidget(j)
        j.definir_projeto(g.projeto)
        g.j, g.e, g.bib = j, j.projeto.edificios[0], j.ligacoes.biblioteca
        g.bib.perguntar = lambda d, pai=None: d
        janelas.append(j)
        return g
    yield feito
    for j in janelas:
        j.ligacoes.fechar()


def com_vista(g):
    g.vista = g.j.abrir_vista_de_trabalho()
    g.painel = g.vista.painel_ligacao
    g.h = type("H", (), {"executar": staticmethod(g.vista.executor)})
    return g


def nomes(faixa):
    return [faixa.lista.itemText(k) for k in range(faixa.lista.count())]


@pytest.mark.parametrize("em_3d", [False, True])
def test_a_ligacao_nova_ja_nasce_com_o_detalhe_guardado(abrir, em_3d):
    g = com_vista(abrir(galpao()))
    v, faixa = g.vista, g.painel.biblioteca
    [m] = fazer(g, lgm.BASE, g.p1, espessura=31.5, largura=420.0, comprimento=430.0)
    v.recarregar()
    v._mostrar_ligacao(m, escolher=True)
    assert not faixa.isHidden() and faixa.botao.isEnabled() and not faixa.lista.isEnabled()
    g.painel.campos["espessura"].definir_valor(37.5)
    g.painel._ao_mudar()
    assert not faixa.botao.isEnabled()                                                      # guarda o que está no modelo
    g.painel.campos["espessura"].definir_valor(31.5)
    g.painel._ao_mudar()
    faixa.botao.click()
    [d] = g.bib.ler().detalhes
    assert d.perfis == [HP] and faixa.lista.currentText() == d.nome

    n = com_vista(abrir(galpao()))                                                          # outra obra
    v, faixa = n.vista, n.painel.biblioteca
    if em_3d:
        v.abrir_3d()
    v.usar(lgm.BASE)
    assert n.painel.campos["espessura"].valor() == 25.0                                     # sem peças, os valores do painel
    v._peca_clicada(n.p1.id, False)
    assert n.painel.campos["espessura"].valor() == 31.5 and faixa.lista.currentText() == d.nome and faixa.botao.isHidden()
    v._peca_clicada(n.p2.id, False)
    assert "Todas com o detalhe da biblioteca" in n.painel.resumo.text() and v.aplicar_ligacao()
    assert {lados(c) for c in n.e.chapas_metalicas} == {(420.0, 430.0)} and {c.espessura for c in n.e.chapas_metalicas} == {31.5}
    v.usar(lgm.BASE)                                                                        # os valores de outro perfil não ficam no painel
    assert n.painel.valores()["espessura"] == 25.0 and n.painel.valores()["largura"] is None


def test_mudar_um_valor_passa_a_mandar_o_painel(abrir):
    g = com_vista(abrir(galpao()))
    v, faixa = g.vista, g.painel.biblioteca
    g.bib.mudar(lambda b: bl.guardar(b, detalhe("Grossa")))
    g.bib.mudar(lambda b: bl.guardar(b, detalhe("Média", parametros={"espessura": 22.4})))
    v.usar(lgm.BASE)
    v._peca_clicada(g.p1.id, False)
    assert nomes(faixa)[1:] == ["Grossa", "Média"] and faixa.lista.currentIndex() == 1
    g.painel.campos["espessura"].definir_valor(40.0)
    g.painel._ao_mudar()
    assert faixa.lista.currentIndex() == 0
    v._peca_clicada(g.p2.id, False)
    assert g.painel.campos["espessura"].valor() == 40.0                                     # outra peça não traz a biblioteca de volta
    faixa.escolhida.emit(faixa.lista.itemData(2))
    assert g.painel.campos["espessura"].valor() == 22.4 and faixa.lista.currentText() == "Média"
    faixa.escolhida.emit("")
    assert g.painel.campos["espessura"].valor() == 40.0
    assert v.aplicar_ligacao() and {c.espessura for c in g.e.chapas_metalicas} == {40.0}


def test_cada_ligacao_com_o_detalhe_dos_perfis_dela(abrir):
    g = com_vista(abrir(galpao()))
    v = g.vista
    g.bib.mudar(lambda b: bl.guardar(b, detalhe("A", lgm.SIMPLES, "alma", (W310, HP), parametros={"espessura": 12.5})))
    v.usar(lgm.SIMPLES)
    v.definir_selecao({g.v1.id, g.v3.id, g.p1.id})
    v._atualizar_ligacao()
    assert "1 com o detalhe da biblioteca" in g.painel.resumo.text() and v.aplicar_ligacao()
    por_viga = {x.pecas[0]: chapa(g, x, next(k for k in x.criadas if k.startswith("CH"))).espessura for x in g.e.ligacoes_metalicas}
    assert por_viga == {g.v1.id: 12.5, g.v3.id: 9.5}


def test_trocar_o_detalhe_da_que_ja_existe_e_copiar_sem_a_biblioteca(abrir):
    g = com_vista(abrir(galpao()))
    v, faixa = g.vista, g.painel.biblioteca
    [m] = fazer(g, lgm.BASE, g.p1)
    g.bib.mudar(lambda b: bl.guardar(b, detalhe()))
    v.recarregar()
    v._mostrar_ligacao(m, escolher=True)
    assert faixa.lista.currentIndex() == 0 and faixa.lista.isEnabled()
    faixa.escolhida.emit(faixa.lista.itemData(1))
    assert g.e.chapas_metalicas[0].espessura == 25.0 and v.aplicar_ligacao() and g.e.chapas_metalicas[0].espessura == 31.5
    assert faixa.lista.currentText() == "A"
    v.copiar_ligacao(True)
    assert faixa.isHidden()
    v._peca_clicada(g.p2.id, False)
    assert v.aplicar_ligacao()
    v._esc()
    escrava = g.e.ligacoes_metalicas[1]
    v._mostrar_ligacao(escrava, escolher=True)
    assert not faixa.isHidden() and not faixa.lista.isEnabled()                             # segue a mestre


def test_a_janela_edita_ordena_usa_e_apaga(abrir, qtbot):
    g = com_vista(abrir(galpao()))
    g.j.registro.executar("metalica.biblioteca_ligacoes")
    jan = g.bib.janela
    assert not jan.aviso.isHidden() and "ainda não tem" in jan.aviso.text() and not jan.usar_bt.isEnabled()
    for d in (detalhe("Um"), detalhe("Dois", nota="para mezanino")):
        g.bib.mudar(lambda b, d=d: bl.guardar(b, d))
    assert jan.aviso.isHidden() and jan.arvore.topLevelItemCount() == 2
    jan.arvore.setCurrentItem(jan.arvore.topLevelItem(1))
    assert "Dois" in jan.texto.text() and "31,5 mm" in jan.texto.text() and not jan.botoes["descer"].isEnabled()
    jan.botoes["subir"].click()
    assert [d.nome for d in g.bib.ler().detalhes] == ["Dois", "Um"] and jan.arvore.selectedItems()[0].text(0) == "Dois"
    g.bib.perguntar = lambda d, pai=None: _com_nome(d, "Primeira")
    jan.botoes["editar"].click()
    assert [d.nome for d in g.bib.ler().detalhes] == ["Primeira", "Um"]
    jan.usar_bt.click()
    assert g.vista.tipo_da_ligacao == lgm.BASE and g.painel.campos["espessura"].valor() == 31.5
    g.vista._peca_clicada(g.p1.id, False)
    assert g.vista.aplicar_ligacao() and g.e.chapas_metalicas[0].espessura == 31.5
    jan.filtro.setText("mezanino")
    assert jan.arvore.topLevelItemCount() == 1 and not jan.botoes["descer"].isEnabled()
    jan.confirmar = lambda texto: False
    jan.botoes["apagar"].click()
    assert len(g.bib.ler().detalhes) == 2
    jan.confirmar = lambda texto: True
    jan.botoes["apagar"].click()
    assert [d.nome for d in g.bib.ler().detalhes] == ["Um"] and len(g.e.chapas_metalicas) == 1
    jan.close()


def _com_nome(d, nome):
    d = copy.deepcopy(d)
    d.nome = nome
    return d


def test_o_dialogo(qtbot):
    from estructo_ui.janelas.biblioteca_ligacoes import DialogoDetalhe
    ja = detalhe("Base pesada")
    dlg = DialogoDetalhe(bl.Biblioteca([ja]), detalhe("Base"))
    qtbot.addWidget(dlg)
    dlg.nome.setText("base PESADA")
    assert "será trocado" in dlg.barra.motivo.text() and dlg.barra.botao_aplicar.text() == "Trocar"
    dlg.nome.setText(" ")
    assert not dlg.barra.botao_aplicar.isEnabled()
    dlg.nome.setText("Geral")
    dlg.so[0].setChecked(False)
    assert dlg.resultado().perfis == [""] and dlg.resultado().nome == "Geral"
    calculado = DialogoDetalhe(bl.Biblioteca(), detalhe(entrada={"tipo": "base"}))
    qtbot.addWidget(calculado)
    assert not calculado.so[0].isEnabled()                                                  # as medidas calculadas são destes perfis


def test_arquivo_estragado_avisa_e_nao_se_perde(abrir, tmp_path):
    g = com_vista(abrir(galpao()))
    g.bib.caminho.write_text("{", encoding="utf-8")
    assert g.bib.ler().detalhes == [] and not g.bib.mudar(lambda b: bl.guardar(b, detalhe()))
    assert "não foi gravada" in g.j.statusBar().currentMessage() and g.bib.caminho.read_text(encoding="utf-8") == "{"
    jan = g.bib.abrir()
    assert "não se lê" in jan.aviso.text()
    jan.close()


def test_nas_ligacoes_do_projeto(abrir, qtbot):
    g = girado()
    x = calculada(g)
    g = abrir(g)
    lista = g.j.ligacoes.abrir_lista()

    def acoes():
        lista._montar_menu_da_biblioteca()
        return {a.text(): a for a in lista.menu_biblioteca.actions() if a.text()}
    assert "Escolha uma ligação para guardar ou usar um detalhe" in acoes()
    lista.arvore.topLevelItem(0).setSelected(True)
    acoes()[f"Guardar o detalhe de {x.nome}…"].trigger()
    [d] = g.bib.ler().detalhes
    assert acoes()[f"Usar «{d.nome}» em {x.nome}"].isChecked()
    assert d.entrada["t_chapa"] == 22.4

    n = girado()
    carregar(n)
    n = abrir(n)
    avisos = []
    n.j.ligacoes.avisou.connect(avisos.append)
    assert n.j.ligacoes.sugerir(0.3)
    # na cobertura a chapa estendida não cabe no pilar, que acaba no topo da viga (D-4423): lá fica a sugerida
    na_mesa = [y for y in n.e.ligacoes_projeto if y.no == lgp.MESA]
    com = [y for y in na_mesa if "fim_do_pilar" not in y.entrada]
    assert len(com) < len(na_mesa) and all(y.entrada["t_chapa"] != 22.4 for y in na_mesa if y not in com)
    assert com and all(y.entrada["t_chapa"] == 22.4 and y.origem == lgp.DO_PORTICO and not y.resultado for y in com) and "Da biblioteca" in avisos[-1]
    alvo = com[0]
    y = copy.deepcopy(alvo)
    y.entrada["t_chapa"] = 9.5
    n.j.ligacoes.guardar(y)
    assert n.bib.usar_na_ligacao(alvo.id, d.id) and do_projeto(n, alvo.id).entrada["t_chapa"] == 22.4
    assert not n.bib.usar_na_ligacao(alvo.id, d.id) and "já tem" in avisos[-1]


def test_no_enrijecedor_posto_com_um_clique_a_posicao_e_a_do_clique(abrir, monkeypatch):
    """MET.36b: o detalhe guardado entra sozinho e não tira o enrijecedor do ponto clicado, a 1.500 mm do início da V1."""
    from types import SimpleNamespace

    from PySide6.QtCore import QPointF
    g = com_vista(abrir(galpao()))
    d = bl.DetalheGuardado("Enrijecedor", lgm.ENRIJECEDORES, "", [""], parametros={**lgm.padroes(lgm.ENRIJECEDORES), "espessura": 16.0})
    g.bib.mudar(lambda b: bl.guardar(b, d))
    v = g.vista
    v.abrir_3d()
    v.usar(lgm.ENRIJECEDORES)
    monkeypatch.setattr(v, "_lugar_em", lambda _i, _q: SimpleNamespace(posicao=1500.0))
    v.quadro.ultimo_clique = QPointF(10.0, 10.0)
    assert v._por_no_ponto(g.v1.id)
    assert (g.painel.valores()["posicao"], g.painel.valores()["espessura"]) == (1500.0, 16.0)
    assert v.aplicar_ligacao()
    x = g.e.ligacoes_metalicas[-1]
    assert (x.parametros["posicao"], x.parametros["espessura"]) == (1500.0, 16.0)
    assert v.painel_ligacao.guardados[lgm.ENRIJECEDORES]["posicao"] is None and v.painel_ligacao.guardados[lgm.ENRIJECEDORES]["espessura"] != 16.0


def test_ligar_pecas_tambem_usa_o_detalhe_guardado(abrir):
    """MET.36: o programa escolhe a chapa de topo pelas peças, e a biblioteca dá a espessura."""
    g = com_vista(abrir(galpao()))
    d = bl.DetalheGuardado("Do escritório", lgm.TOPO, "alma", ["", ""], parametros={"espessura": 31.5})
    g.bib.mudar(lambda b: bl.guardar(b, d))
    g.vista.ligar_pecas()
    g.vista._pecas_da_ligacao([g.p1.id], False)
    g.vista._pecas_da_ligacao([g.v1.id], False)
    assert g.vista.tipo_da_ligacao == lgm.TOPO and g.painel.biblioteca.lista.currentText() == "Do escritório"
    assert g.vista.aplicar_ligacao() and g.e.ligacoes_metalicas[-1].parametros["espessura"] == 31.5


def test_a_figura_escolhida_na_categoria_manda_e_o_detalhe_do_escritorio_fica_na_lista(abrir):
    """MET.38 com a AS.3: quem clica numa figura quer a dela; o detalhe guardado entra quando se escolhe na lista."""
    g = com_vista(abrir(galpao()))
    v, faixa = g.vista, g.painel.biblioteca
    g.bib.mudar(lambda b: bl.guardar(b, detalhe("Do escritório", parametros={"espessura": 22.4, "chumbador": "Gancho em J"})))
    v.usar("base-parabolt")
    v._peca_clicada(g.p1.id, False)
    assert g.painel.valores()["chumbador"] == "Parabolt" and g.painel.valores()["espessura"] != 22.4
    assert nomes(faixa)[1:] == ["Do escritório"] and faixa.lista.currentIndex() == 0
    faixa.escolhida.emit(faixa.lista.itemData(1))
    assert g.painel.valores()["chumbador"] == "Gancho em J" and g.painel.valores()["espessura"] == 22.4
