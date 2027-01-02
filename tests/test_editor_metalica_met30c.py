"""MET.30c: as tags e os símbolos de solda que se arrastam, dobram e apontam para várias peças; as tags que leem espessura e dimensão; os botões de
solda.

Oráculos: a ch1 é 220 × 400 × 12,5 em ASTM A36 e a B1 é 360 × 480 × 25 (`capturar_met25.montar`); as posições, por contas à mão."""
from __future__ import annotations

import copy
import math

import numpy as np
import pytest

from estructo.aplicacoes import detalhar as dtl
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_editor as me
from estructo.aplicacoes import metalica_refazer as mr
from estructo.desenho import comandos_documento as cd
from estructo.desenho import cotas_metalica as cm
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_documento as fd
from estructo.desenho import ferramentas_metalica as fm
from estructo.desenho import simbolos_metalica as sm
from estructo.modelo.elementos import DesenhoPlanta

M = fm.PREFIXO


@pytest.fixture(scope="module")
def galpao():
    from tools.bench.capturar_met25 import montar
    p, e, _h, _v = montar()
    return p, e


@pytest.fixture(scope="module")
def folhas(galpao):
    p, e = galpao
    return {d.nome: d for d in md.documentos(e, p.criterios)[0]}


@pytest.fixture
def pilar(folhas):
    return copy.deepcopy(folhas["PM.3"])


def _usar(doc, nome: str, *cliques, **opcoes) -> list:
    f, antes = fd.nova(M + nome, nivel=fm.N_CHAPA, **opcoes), {o.id for o in doc.objetos}
    for q in cliques:
        dif = f.clicar(doc, [], q)
        if dif is not None:
            cd.aplicar(doc, dif)
    assert not dd.validar(doc)
    return [o for o in doc.objetos if o.id not in antes]


def _peca(doc, marca: str) -> tuple:
    """A caixa da peça na vista em que ela aparece maior."""
    return max((x["caixa"] for x in doc.aplicacao["pecas_no_desenho"] if x["marca"] == marca), key=lambda c: (c[2] - c[0]) * (c[3] - c[1]))


def _meio(c) -> tuple:
    return (c[0] + c[2]) / 2, (c[1] + c[3]) / 2


def _fora(c) -> tuple:
    return c[2] + 0.1, c[3] + 0.08


def _chamada(doc, texto: str) -> str:
    return next(o.id for o in doc.objetos if o.conjunto.startswith(cm.MARCA) and o.anotacao is not None and o.anotacao.texto == texto
                and fm.marca_editavel(doc, o.id) is not None)


def _tag(texto="ch1", pontos=((0.0, 0.0), (0.1, 0.1)), **conteudo):
    return DesenhoPlanta(tipo="Marca", pontos=list(pontos), texto=texto, altura_texto=2.0, conteudo={"moldura": "Sem moldura", **conteudo})


def _setas_desenhadas(d) -> list:
    return [q[0] for q in sm.partes(d, 0.01).cheios]


# --- as tags que leem da peça -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("ferramenta, ch1, b1", [("Marca da peça", "ch1", "b1"), ("Espessura da peça", "e = 12,5", "e = 25"),
                                                 ("Dimensão da peça", "220 × 400 × 12,5", "360 × 480 × 25"),
                                                 ("Marca e dimensão", "ch1\n220 × 400 × 12,5", "b1\n360 × 480 × 25")])
def test_tag_le_a_peca_apontada(pilar, ferramenta, ch1, b1):
    c, b = _peca(pilar, "ch1"), _peca(pilar, "b1")
    assert _usar(pilar, ferramenta, _meio(c), _fora(c))[0].anotacao.texto == ch1
    beira = (b[0] + 0.02 * (b[2] - b[0]), b[1] + 0.1 * (b[3] - b[1]))
    assert _usar(pilar, ferramenta, beira, _fora(b))[0].anotacao.texto == b1


def test_nota_mistura_texto_livre_com_os_dados(pilar):
    c = _peca(pilar, "ch1")
    o = _usar(pilar, "Nota associativa", _meio(c), _fora(c), texto="Chapa <marca> em <aco>, L = <comprimento>")[0]
    assert o.anotacao.texto == "Chapa ch1 em ASTM A36, L = 400"


def test_tag_do_perfil_e_da_chapa_sozinha(folhas, pilar):
    m = next(v["caixa"] for v in pilar.aplicacao["projecoes"] if v["nome"] == "mesa 0")
    no_perfil = (_meio(m)[0], m[3] - 0.05)
    assert _usar(pilar, "Dimensão da peça", no_perfil, (m[2] + 0.2, m[3]))[0].anotacao.texto == "HP 250 × 62,0"
    assert _usar(pilar, "Espessura da peça", no_perfil, (m[2] + 0.2, m[3]))[0].anotacao.texto == "e = alma 10,5 / mesa 10,7"
    chapa = copy.deepcopy(folhas["Chapa ch1"])
    assert _usar(chapa, "Espessura da peça", (0.05, 0.05), (-0.1, -0.1))[0].anotacao.texto == "e = 12,5"


def test_desenho_de_antes_pede_para_refazer_e_o_detalhamento_o_completa(galpao, pilar):
    c = _peca(pilar, "ch1")
    del pilar.aplicacao["dados_das_pecas"]
    with pytest.raises(cd.ComandoRecusado, match="Refazer do modelo"):
        _usar(pilar, "Espessura da peça", _meio(c))
    assert _usar(pilar, "Marca da peça", _meio(c), _fora(c))[0].anotacao.texto == "ch1"            # a marca não depende dos dados
    novo = copy.deepcopy(pilar)
    novo.aplicacao["dados_das_pecas"] = {}
    assert dtl._aplicacao_sem_objetos(pilar) == dtl._aplicacao_sem_objetos(novo)                    # não conta como mudança do desenho


# --- mover ------------------------------------------------------------------------------------------------------------------
def test_chamada_da_folha_se_arrasta_pelo_texto_e_pela_ponta(pilar):
    ident = _chamada(pilar, "ch1")
    alvo, cotovelo, _meio_da_linha = fm.pontos_da_chamada(pilar, ident)
    linhas = [o.primitiva.pontos for o in pilar.objetos if o.conjunto == next(x.conjunto for x in pilar.objetos if x.id == ident) and o.primitiva is not None]
    assert any(math.dist(alvo, q) < 1e-9 for p in linhas for q in p)
    quantos = len(pilar.objetos)
    dif = fm.mover_da_chamada(pilar, ident, 1, (cotovelo[0] + 0.3, cotovelo[1] + 0.2))
    cd.aplicar(pilar, dif)
    nova = dif.criados[0].objeto
    assert len(dif.apagados) == 4 and len(pilar.objetos) == quantos - 3                             # texto, duas linhas e seta viram uma tag
    assert nova.anotacao.texto == "ch1" and nova.anotacao.conteudo["modelo"] == "<marca>"
    assert nova.anotacao.pontos[0] == pytest.approx(alvo) and nova.anotacao.pontos[-1] == pytest.approx((cotovelo[0] + 0.3, cotovelo[1] + 0.2))
    cd.aplicar(pilar, dif.inversa())
    assert len(pilar.objetos) == quantos


def test_titulo_da_folha_nao_vira_tag(pilar):
    titulo = next(o for o in pilar.objetos if o.anotacao is not None and o.anotacao.texto == "PM.3")
    assert fm.pontos_da_chamada(pilar, titulo.id) == []


def test_ponta_levada_a_outra_peca_le_a_outra(pilar):
    c, b = _peca(pilar, "ch1"), _peca(pilar, "b1")
    na_b1 = (b[0] + 0.02 * (b[2] - b[0]), b[1] + 0.1 * (b[3] - b[1]))
    o = _usar(pilar, "Espessura da peça", _meio(c), _fora(c))[0]
    cd.aplicar(pilar, fm.mover_da_chamada(pilar, o.id, 0, na_b1))
    depois = next(x for x in pilar.objetos if x.id == o.id).anotacao
    assert depois.texto == "e = 25" and depois.pontos[1] == pytest.approx(_fora(c))
    cd.aplicar(pilar, cd.editar_anotacao(pilar, o.id, texto="VER NOTA 3"))                          # o que se escreve à mão não é trocado
    cd.aplicar(pilar, fm.mover_da_chamada(pilar, o.id, 0, _meio(c)))
    assert next(x for x in pilar.objetos if x.id == o.id).anotacao.texto == "VER NOTA 3"


def test_o_meio_da_linha_vira_dobra_e_endireitar_a_tira(pilar):
    c = _peca(pilar, "ch1")
    o = _usar(pilar, "Marca da peça", _meio(c), _fora(c))[0]
    pts = fm.pontos_da_chamada(pilar, o.id)
    assert len(pts) == 3 and pts[2] == pytest.approx(((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2))
    dobra = (pts[0][0], pts[1][1])
    cd.aplicar(pilar, fm.mover_da_chamada(pilar, o.id, 2, dobra))
    d = next(x for x in pilar.objetos if x.id == o.id).anotacao
    assert d.pontos == [pts[0], pytest.approx(dobra), pts[1]] and sm.dobras(d) == [pytest.approx(dobra)]
    assert any(any(math.dist(q, dobra) < 1e-9 for q in linha) for linha in sm.partes(d, 0.01).linhas)
    assert len(fm.pontos_da_chamada(pilar, o.id)) == 5                                              # três pontos e o meio de dois trechos
    cd.aplicar(pilar, fm.sem_dobras(pilar, o.id))
    assert next(x for x in pilar.objetos if x.id == o.id).anotacao.pontos == [pts[0], pts[1]]
    with pytest.raises(cd.ComandoRecusado, match="não tem dobras"):
        fm.sem_dobras(pilar, o.id)


def test_texto_nao_cai_em_cima_da_ponta(pilar):
    c = _peca(pilar, "ch1")
    o = _usar(pilar, "Marca da peça", _meio(c), _fora(c))[0]
    with pytest.raises(cd.ComandoRecusado, match="em cima da ponta"):
        fm.mover_da_chamada(pilar, o.id, 1, _meio(c))


# --- várias setas -----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("moldura", ["Sem moldura", "Linha", "Retangular", "Círculo"])
def test_duas_setas_saem_do_texto_ou_da_ultima_dobra(moldura):
    d = _tag(pontos=[(0.0, 0.0), (0.2, 0.0), (0.1, 0.1)], setas=2)
    d.conteudo["moldura"] = moldura
    assert _setas_desenhadas(d) == [(0.0, 0.0), (0.2, 0.0)] and not sm.erros(d)
    d.pontos = [(0.0, 0.0), (0.2, 0.0), (0.1, 0.05), (0.1, 0.1)]
    comecos = [q[0] for q in sm.partes(d, 0.01).linhas if q[-1][1] < 0.04]
    assert (0.1, 0.05) in comecos                                                                   # a segunda sai da dobra


def test_adicionar_e_tirar_seta_na_solda(pilar):
    c = _peca(pilar, "ch1")
    o = _usar(pilar, "Solda de filete", (c[2], c[1]), (c[2] + 0.1, c[1] - 0.05))[0]
    outra = (c[2], c[3])
    _usar(pilar, "Adicionar seta", (c[2] + 0.1, c[1] - 0.05), outra)
    d = next(x for x in pilar.objetos if x.id == o.id).anotacao
    assert sm.setas(d) == 2 and d.pontos == [(c[2], c[1]), pytest.approx(outra), pytest.approx((c[2] + 0.1, c[1] - 0.05))]
    assert _setas_desenhadas(d) == [(c[2], c[1]), pytest.approx(outra)]
    cd.aplicar(pilar, fm.sem_a_seta(pilar, o.id, (c[2] + 0.01, c[1])))                              # sai a mais perto do clique
    d = next(x for x in pilar.objetos if x.id == o.id).anotacao
    assert sm.setas(d) == 1 and "setas" not in d.conteudo and d.pontos[0] == pytest.approx(outra)
    with pytest.raises(cd.ComandoRecusado, match="só tem uma seta"):
        fm.sem_a_seta(pilar, o.id, outra)


def test_seta_em_marca_sem_linha_e_recusada(pilar):
    o = _usar(pilar, "Texto", (0.0, -1.0), texto="SEM LINHA")[0]
    with pytest.raises(cd.ComandoRecusado, match="não tem linha"):
        fm.com_a_seta(pilar, o.id, (0.1, 0.1))
    assert sm.erros(_tag(setas=2)) and sm.erros(_tag(setas=0)) and not sm.erros(_tag(setas=1))


def test_arrumar_mantem_todas_as_setas(pilar):
    c = _peca(pilar, "ch1")
    o = _usar(pilar, "Marca da peça", _meio(c), (c[0] + 0.001, c[1] + 0.001))[0]
    cd.aplicar(pilar, fm.com_a_seta(pilar, o.id, (c[2], c[3])))
    cd.aplicar(pilar, me.arrumar_marcas(pilar, [o.id]))
    d = next(x for x in pilar.objetos if x.id == o.id).anotacao
    assert sm.setas(d) == 2 and d.pontos[:2] == [pytest.approx(_meio(c)), pytest.approx((c[2], c[3]))]


# --- solda ------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("nome, tipo, dois, contorno", [("Solda de filete", "Filete", False, False), ("Filete dos dois lados", "Filete", True, False),
                                                        ("Filete em todo o contorno", "Filete", False, True), ("Solda de meio V", "Meio V (bisel)", False, False),
                                                        ("Solda em V", "Chanfro em V", False, False)])
def test_botao_de_solda_poe_o_simbolo_direto(pilar, nome, tipo, dois, contorno):
    longe = (50.0, 50.0)                                                                            # fora das peças: a última perna usada
    e = sm.completar(_usar(pilar, nome, longe, (50.1, 50.1), tamanho="8")[0].anotacao.conteudo)
    assert e["abaixo"]["tipo"] == tipo and e["acima"]["tipo"] == (tipo if dois else "Nenhuma") and e["contorno"] is contorno
    assert e["abaixo"]["tamanho"] == ("8" if tipo == "Filete" else "")


def test_filete_do_botao_usa_a_perna_do_modelo(pilar):
    x = next(x for x in pilar.aplicacao["pecas_no_desenho"] if x["marca"] == "ch1")
    o = _usar(pilar, "Solda de filete", _meio(_peca(pilar, "ch1")), _fora(_peca(pilar, "ch1")), tamanho="8")[0]
    assert o.anotacao.conteudo["abaixo"]["tamanho"] == x["solda"]["abaixo"]["tamanho"] == "5"


def test_cordao_segue_a_junta_do_lado_escolhido(pilar):
    o = _usar(pilar, "Cordão de solda", (0.0, 0.0), (0.16, 0.0), (0.05, -0.02))[0]                  # 1:10: escama de 1,6 mm = 16 mm; cabem 10
    ys, xs = [q[1] for q in o.primitiva.pontos], [q[0] for q in o.primitiva.pontos]
    assert o.nivel == fm.N_SOLDA and len(xs) == 10 * 5 + 1 and (min(xs), max(xs)) == pytest.approx((0.0, 0.16))
    assert max(ys) == 0.0 and min(ys) == pytest.approx(-0.95 * 0.016)


def test_filete_em_corte_tem_a_perna_da_peca(pilar):
    o = _usar(pilar, "Filete em corte", (50.0, 50.0), (49.9, 50.1), perna=8.0)[0]
    assert o.anotacao.tipo == "Hachura" and o.anotacao.pontos == [(50.0, 50.0), pytest.approx((49.992, 50.0)), pytest.approx((50.0, 50.008))]
    with pytest.raises(cd.ComandoRecusado, match="diagonal"):
        _usar(pilar, "Filete em corte", (50.0, 50.0), (50.0, 50.1))


# --- refazer do modelo ------------------------------------------------------------------------------------------------------
def test_refazer_le_a_peca_de_novo_e_mantem_o_lugar(galpao, folhas):
    """A ch1 passa a 450 de altura: as tags leem a chapa nova, a movida fica onde foi posta e não volta a sair a da folha."""
    p, e = galpao
    antes, doc = folhas["PM.3"], copy.deepcopy(folhas["PM.3"])
    c = _peca(doc, "ch1")
    dimensao = _usar(doc, "Dimensão da peça", _meio(c), (c[2] + 0.2, c[1]))[0]
    livre = _usar(doc, "Texto com linha", _meio(c), (c[2] + 0.2, c[1] + 0.1), texto="LIXAR")[0]
    solda = _usar(doc, "Filete em todo o contorno", (c[2], c[1]), (c[2] + 0.1, c[1] - 0.05))[0]
    cd.aplicar(doc, fm.com_a_seta(doc, solda.id, (c[0], c[1])))
    ident = _chamada(doc, "ch1")
    lugar = fm.pontos_da_chamada(doc, ident)[1]
    quantas = sum(o.anotacao is not None and o.anotacao.texto == "ch1" for o in doc.objetos)
    dif = fm.mover_da_chamada(doc, ident, 1, (lugar[0] - 0.05, lugar[1] + 0.05))
    cd.aplicar(doc, dif)
    movida = dif.criados[0].objeto.id
    doc.aplicacao["originais"] = mr.originais(antes, doc)
    outro = copy.deepcopy(e)
    for ch in outro.chapas_metalicas[:3]:
        ch.contorno = [(0, 0), (0.22, 0), (0.22, 0.45), (0, 0.45)]
    novo = copy.deepcopy(doc)
    cd.aplicar(novo, mr.refazer(outro, p.criterios, doc).diferenca)
    assert not dd.validar(novo)
    por_id = {o.id: o.anotacao for o in novo.objetos if o.anotacao is not None}
    assert por_id[dimensao.id].texto == "220 × 450 × 12,5" and por_id[livre.id].texto == "LIXAR"
    d = por_id[solda.id]
    assert sm.setas(d) == 2 and d.pontos[1][1] == pytest.approx(d.pontos[0][1], abs=1e-6) and d.pontos[0][0] - d.pontos[1][0] == pytest.approx(c[2] - c[0], abs=1e-6)
    marca = por_id[movida].texto
    assert sum(t.texto == marca for t in por_id.values()) == quantas                                # nenhuma chamada a mais nem a menos


# --- a peça certa sob a ponta -------------------------------------------------------------------------------------------------
def _na_chamada_do_corte(doc, texto: str, corte: str) -> tuple:
    """(id, ponta) da chamada que a folha pôs no corte."""
    v = next(v["caixa"] for v in doc.aplicacao["projecoes"] if v["nome"] == f"corte {corte}")
    for o in doc.objetos:
        if o.conjunto.startswith(cm.MARCA) and o.anotacao is not None and o.anotacao.texto == texto and fm.marca_editavel(doc, o.id) is not None:
            ponta = fm.pontos_da_chamada(doc, o.id)[0]
            if v[0] <= ponta[0] <= v[2] and v[1] <= ponta[1] <= v[3]:
                return o.id, ponta
    raise AssertionError(f"{texto} não está no corte {corte}")


def test_no_corte_a_tag_le_a_chapa_e_nao_o_perfil(pilar):
    _ident, ponta = _na_chamada_do_corte(pilar, "ch1", "B")
    longe = (ponta[0] + 0.1, ponta[1] + 0.1)
    assert _usar(pilar, "Espessura da peça", ponta, longe)[0].anotacao.texto == "e = 12,5"
    assert _usar(pilar, "Marca da peça", ponta, longe)[0].anotacao.texto == "ch1"


def test_fora_das_pecas_a_tag_de_medida_e_recusada(pilar):
    v = next(v["caixa"] for v in pilar.aplicacao["projecoes"] if v["nome"] == "mesa 0")
    with pytest.raises(cd.ComandoRecusado, match="clique em cima"):
        _usar(pilar, "Espessura da peça", (v[0] - 0.05, v[3] + 0.05))
    assert _usar(pilar, "Marca da peça", (v[0] - 0.05, v[3] + 0.05), (v[0] - 0.2, v[3] + 0.1))[0].anotacao.texto == "PM.3"


def test_segundo_perfil_do_conjunto_da_a_dimensao_dele(galpao):
    """A viga W 310 × 38,7 soldada no pilar: tw = 5,8 e tf = 9,7 (tabela do fabricante)."""
    from estructo.modelo import comandos as cmd
    from estructo.modelo import pecas_soldadas as ps
    p, e = copy.deepcopy(galpao)
    viga = next(v for q in e.pavimentos for v in q.vigas)
    cmd.aplicar(e, ps.soldar(e, e.pilares[0].id, [viga.id]))
    # a ponta da viga soldada, a 6 m do pilar dela, é uma viga que chega no pilar do meio, e não um pilar sob a viga
    nos = mc.nos(md.montar(e, p.criterios).o.cena)
    assert {n.tipo for n in nos} == {mc.NO_PILAR}
    assert [len(n.vigas) for n in nos if np.allclose(n.ponto, (6000, 0, 3845), atol=1)] == [2]
    doc = next(d for d in md.documentos(e, p.criterios)[0] if sum(x[1] == "Perfil" for x in (d.aplicacao.get("ancoras") or {}).get("corpos", ())) > 1)
    lidas = set()
    for v in doc.aplicacao["projecoes"]:
        x0, y0, x1, y1 = v["caixa"]
        for k in range(1, 20):
            for n in range(1, 20):
                q = fm.pecas_no_ponto(doc, (x0 + (x1 - x0) * k / 20, y0 + (y1 - y0) * n / 20))
                lidas |= {fm.texto_associado(doc, "<dimensao>: <espessura>", x) for x in q if x["tipo"] == "Perfil"}
    assert lidas == {"HP 250 × 62,0: alma 10,5 / mesa 10,7", "W 310 × 38,7: alma 5,8 / mesa 9,7"}


def test_so_a_viga_soldada_chega_no_pilar_da_ponta(galpao):
    """A viga de x = 6 a 12 m soldada no pilar do meio: no de x = 12 m só chega a ponta dela, e o pilar do meio não vira um pilar que passa."""
    from estructo.modelo import comandos as cmd
    from estructo.modelo import pecas_soldadas as ps
    p, e = copy.deepcopy(galpao)
    viga = next(v for q in e.pavimentos for v in q.vigas)
    assert viga.pontos == [(0, 0), (6, 0), (12, 0)]
    viga.pontos = viga.pontos[1:]
    meio = next(x for x in e.pilares if np.allclose((x.x, x.y), (6, 0)))
    cmd.aplicar(e, ps.soldar(e, meio.id, [viga.id]))
    nos = mc.nos(md.montar(e, p.criterios).o.cena)
    n = next(n for n in nos if np.allclose(n.ponto, (12000, 0, 3845), atol=1))
    assert n.tipo == mc.NO_PILAR and [v.elemento for v in n.vigas] == ["Pilar"]
    md.documentos(e, p.criterios)


def test_ponta_um_pouco_fora_da_peca_continua_ligada_a_ela(pilar):
    c, b = _peca(pilar, "ch1"), _peca(pilar, "b1")
    o = _usar(pilar, "Espessura da peça", (c[2] + 0.005, _meio(c)[1]), _fora(c))[0]
    assert o.anotacao.texto == "e = 12,5"
    cd.aplicar(pilar, fm.mover_da_chamada(pilar, o.id, 0, (b[0] + 0.02 * (b[2] - b[0]), b[1] + 0.1 * (b[3] - b[1]))))
    assert next(x for x in pilar.objetos if x.id == o.id).anotacao.texto == "e = 25"


def test_tirar_a_primeira_seta_le_a_peca_da_que_fica(pilar):
    c, b = _peca(pilar, "ch1"), _peca(pilar, "b1")
    na_b1 = (b[0] + 0.02 * (b[2] - b[0]), b[1] + 0.1 * (b[3] - b[1]))
    o = _usar(pilar, "Espessura da peça", _meio(c), _fora(c))[0]
    cd.aplicar(pilar, fm.com_a_seta(pilar, o.id, na_b1))
    cd.aplicar(pilar, fm.sem_a_seta(pilar, o.id, _meio(c)))
    assert next(x for x in pilar.objetos if x.id == o.id).anotacao.texto == "e = 25"


def test_marcar_todas_poe_tags_que_se_releem(pilar):
    pilar.objetos = [o for o in pilar.objetos if not o.conjunto.startswith(cm.MARCA)]
    cd.aplicar(pilar, me.marcar_todas(pilar))
    o = next(o for o in pilar.objetos if o.anotacao is not None and o.anotacao.tipo == "Marca" and o.anotacao.texto == "ch1")
    b = _peca(pilar, "b1")
    cd.aplicar(pilar, fm.mover_da_chamada(pilar, o.id, 0, (b[0] + 0.02 * (b[2] - b[0]), b[1] + 0.1 * (b[3] - b[1]))))
    assert next(x for x in pilar.objetos if x.id == o.id).anotacao.texto == "b1"


def test_barra_da_trelica_da_o_perfil_dela():
    from test_pilar_trelicado_met20f import _galpao_trelicado
    p, e = _galpao_trelicado()
    doc = next(d for d in md.documentos(e, p.criterios)[0] if d.nome == "PT.1")
    perfis = {b.perfil for b in e.barras_metalicas}
    vistos = set()
    for x in doc.aplicacao["barras_do_desenho"]:
        meio = ((x["a"][0] + x["b"][0]) / 2, (x["a"][1] + x["b"][1]) / 2)
        vistos.add(_usar(doc, "Dimensão da peça", meio, (meio[0] + 1.0, meio[1] + 0.3))[0].anotacao.texto)
    assert len(vistos) > 1 and vistos <= perfis


def test_peca_sem_o_dado_recusa_a_tag(pilar):
    pilar.aplicacao["dados_das_pecas"]["ch1"]["espessura"] = ""
    with pytest.raises(cd.ComandoRecusado, match="não tem esse dado"):
        _usar(pilar, "Espessura da peça", _meio(_peca(pilar, "ch1")))


def test_limite_de_setas_avisa(pilar):
    c = _peca(pilar, "ch1")
    o = _usar(pilar, "Marca da peça", _meio(c), _fora(c))[0]
    for k in range(22):
        cd.aplicar(pilar, fm.com_a_seta(pilar, o.id, (c[0] + 0.001 * k, c[1])))
    assert not dd.validar(pilar)
    with pytest.raises(cd.ComandoRecusado, match="limite"):
        fm.com_a_seta(pilar, o.id, (c[0], c[3]))


def test_refazer_troca_a_marca_da_chamada_arrastada_no_corte(galpao, folhas):
    """Só a chapa do primeiro pilar cresce: ela ganha outra marca, e a chamada arrastada no corte acompanha as da folha."""
    p, e = galpao
    antes, doc = folhas["PM.3"], copy.deepcopy(folhas["PM.3"])
    ident, ponta = _na_chamada_do_corte(doc, "ch1", "B")
    dif = fm.mover_da_chamada(doc, ident, 1, (ponta[0] + 0.15, ponta[1] + 0.1))
    cd.aplicar(doc, dif)
    doc.aplicacao["originais"] = mr.originais(antes, doc)
    dona = next(i for i in doc.aplicacao["elementos"] if any(i == ch.id for ch in e.chapas_metalicas))
    outro = copy.deepcopy(e)
    next(ch for ch in outro.chapas_metalicas if ch.id == dona).contorno = [(0, 0), (0.22, 0), (0.22, 0.45), (0, 0.45)]
    novo = copy.deepcopy(doc)
    cd.aplicar(novo, mr.refazer(outro, p.criterios, doc).diferenca)
    nova = next(x[0] for x in novo.aplicacao["ancoras"]["corpos"] if x[1] == "Chapa" and x[0] not in {y[0] for y in doc.aplicacao["ancoras"]["corpos"]})
    assert next(o.anotacao.texto for o in novo.objetos if o.id == dif.criados[0].objeto.id) == nova
