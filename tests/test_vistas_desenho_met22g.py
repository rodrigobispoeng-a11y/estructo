"""MET.22g e MET.22e: grupos, vistas para a prancha, escolha do que detalhar e formato da folha por conjunto de peças. As contas esperadas são
feitas à mão sobre o galpão das capturas: pilares em x = 0, 6 e 12 m e y = 0 e 8 m, vigas de ponta a ponta nos níveis 4,00 e 7,00."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aplicacoes import metalica_criadas as mk
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_folha as mf
from estructo.desenho import etapas_detalhamento as ed
from estructo.desenho import folha as fl
from estructo.desenho import folhas_metalicas as fm
from estructo.desenho import gerar_folhas as gf
from estructo.modelo import comandos as cm
from estructo.modelo import organizador as org
from estructo.modelo import vistas_desenho as vd
from estructo.modelo import vistas_trabalho as vt
from estructo.modelo.layers_modelo import LayersDoEdificio
from tools.bench.capturar_met21b import galpao


@pytest.fixture
def obra():
    p, e = galpao()
    return p, e, md.montar(e, p.criterios)


def _viga(e, nome, pavimento="Mezanino"):
    return next(v for q in e.pavimentos if q.nome == pavimento for v in q.vigas if v.nome == nome)


def _textos(doc):
    return {t for x in doc.objetos for y in (x.primitiva, x.anotacao) if (t := getattr(y, "texto", ""))}


# --- a caixa ------------------------------------------------------------------------------------------------------------
def test_caixa_em_volta_dos_pontos():
    v = vd.em_volta(vd.VistaDesenho(), [(1, 2, 0), (5, 3, 7)], 0.5)
    assert v.centro == pytest.approx((3.0, 2.5, 3.5))
    assert (v.largura, v.altura, v.profundidade) == pytest.approx((5.0, 8.0, 2.0))         # 4 + 1, 7 + 1 e 1 + 1
    assert v.normal == (0.0, -1.0, 0.0)                                                    # quem olha a frente está em −Y


def test_virar_e_trocar_o_tipo_guardam_a_regiao():
    v = vd.VistaDesenho(centro=(1.0, 2.0, 3.0), largura=8.0, altura=5.0, profundidade=2.0)
    direita = vd.virada(v, vd.LADOS[vd.DIREITA])
    assert (direita.largura, direita.altura, direita.profundidade) == (2.0, 5.0, 8.0) and direita.normal == (1.0, 0.0, 0.0)
    planta = vd.com_tipo(v, vd.PLANTA)
    assert (planta.largura, planta.altura, planta.profundidade) == (8.0, 2.0, 5.0) and planta.normal == (0.0, 0.0, 1.0)
    volta = vd.com_tipo(planta, vd.ELEVACAO)
    assert sorted(volta.caixa) == sorted(v.caixa) == sorted(planta.caixa)


def test_regiao_corta_a_peca_no_limite(obra):
    _p, e, o = obra
    v1 = _viga(e, "V1")                                     # de x = 0 a 12, em y = 0
    v = vd.da_regiao(e, (-1.0, -1.0), (7.0, 6.0))
    assert (v.largura, v.profundidade) == pytest.approx((8.0, 7.0)) and v.centro[:2] == pytest.approx((3.0, 2.5))
    parte = mk.recortada(o.cena, mk.Janela.da_vista(v))
    minha = [p for p in parte.pecas if p.elemento_id == v1.id]
    assert max(c.caixa[1][0] for p in minha for c in p.corpos) == pytest.approx(7000.0, abs=0.1)
    achados = {p.elemento_id for p in parte.pecas}
    dentro = {x.id for x in e.pilares if x.x < 7 and x.y < 6}
    assert dentro <= achados and not achados & {x.id for x in e.pilares if x.id not in dentro}


def test_elevacao_do_eixo_so_pega_o_plano_dele(obra):
    _p, e, o = obra
    plano = next(x for x in vt.prontas(e) if x.vertical and abs(x.u[0]) == 1 and abs(x.origem[1]) < 1e-6)
    v = vd.do_eixo(e, plano)
    d, aviso = mk.documento(o.o, o.cena, v)
    assert not aviso
    achados = set(d.aplicacao["elementos"])
    da_frente = {p.id for p in e.pilares if p.y == 0} | {_viga(e, "V1", q).id for q in ("Mezanino", "Cobertura")}
    assert da_frente <= achados and not achados & {p.id for p in e.pilares if p.y == 8}


def test_vista_do_grupo_so_mostra_o_grupo_e_acompanha(obra):
    _p, e, o = obra
    v1 = _viga(e, "V1")
    g = org.GrupoOrganizador("Uma viga", chaves=[v1.id])
    e.grupos_3d.append(g)
    v = vd.VistaDesenho(nome="Viga", tipo=vd.PERSPECTIVA, grupo_id=g.id, acompanha=True)
    d, _ = mk.documento(o.o, o.cena, v)
    assert set(d.aplicacao["elementos"]) & {p.id for p in e.pilares} == set() and v1.id in d.aplicacao["elementos"]
    caixa = mk.ajustada(e, o.cena, v)
    assert 11.0 < caixa.largura - 2 * vd.FOLGA <= 12.0 and caixa.profundidade < 1.0       # a viga entre as faces dos pilares
    g.chaves = [e.pilares[0].id]
    assert mk.ajustada(e, o.cena, v).altura > 7.0
    g.chaves = []
    assert mk.documento(o.o, o.cena, v)[0] is None


def test_ligacao_escolhida_segue_o_no_e_as_vistas_pedidas(obra):
    _p, e, o = obra
    base = next(x for x in o.lugares if x.tipo == vd.BASE and e.pilares[4].id in x.elementos)
    assert base.ponto[:2] == pytest.approx([6000.0, 8000.0], abs=1.0)                     # P5
    v = mk.da_ligacao(base, "Base do P5")
    assert v.vistas == [vd.SUPERIOR, vd.LATERAL, vd.TRES_D] and mk.achar(v, o.lugares) is base
    textos = _textos(mk.documento_da_ligacao(o.o, o.cena, v, o.lugares)[0])
    assert {"VISTA SUPERIOR EM CORTE", "VISTA LATERAL", "PERSPECTIVA", "BASE DO P5"} <= textos and "VISTA FRONTAL" not in textos
    v.centro = (v.centro[0] + 1.0, *v.centro[1:])                                         # o pilar não está mais ali
    d, aviso = mk.documento_da_ligacao(o.o, o.cena, v, o.lugares)
    assert d is None and "não está mais" in aviso


def test_titulo_e_escala_por_vista(obra):
    _p, e, o = obra
    v = vd.da_regiao(e, (-1.0, -1.0), (7.0, 6.0))
    v.nome, v.escala = "Corte do escritório", 75
    d, _ = mk.documento(o.o, o.cena, v)
    assert d.escala == 75 and "CORTE DO ESCRITÓRIO" in _textos(d)


def test_vistas_invalidas():
    ruim = [vd.VistaDesenho("A", largura=0.0), vd.VistaDesenho("a", tipo="Foto"), vd.VistaDesenho(""), vd.VistaDesenho("L", vd.LIGACAO),
            vd.VistaDesenho("U", u=(2.0, 0.0, 0.0))]
    erros = " ".join(vd.validar_vistas_de_desenho(ruim))
    for trecho in ("A: largura", "Duas vistas", "a: tipo", "sem nome", "L: escolha ao menos uma vista", "U: direção"):
        assert trecho in erros
    assert not vd.validar_vistas_de_desenho([vd.VistaDesenho("Boa")])


def test_girar_o_edificio_leva_a_vista(obra):
    _p, e, _o = obra
    e.vistas_desenho.append(vd.VistaDesenho("V", centro=(6.0, 0.0, 3.0), azimute=-135.0))
    cm.aplicar(e, cm.transformar_edificio(e, 0.0, 0.0, math.pi / 2))
    v = e.vistas_desenho[0]
    assert v.centro == pytest.approx((0.0, 6.0, 3.0)) and v.u == pytest.approx((0.0, 1.0, 0.0)) and v.azimute == pytest.approx(-45.0)


# --- os grupos ----------------------------------------------------------------------------------------------------------
def test_incluir_e_excluir_do_grupo():
    g = org.GrupoOrganizador("G", chaves=["a", "b@p1#0", "b@p2#0"])
    assert org.com(g, ["b", "c"]) == ["a", "b", "c"]                                      # o elemento inteiro toma o lugar das peças
    assert org.sem(g, ["b"]) == ["a"] and org.sem(g, ["x"]) == g.chaves


def test_grupo_oculto_e_bloqueado(obra):
    _p, e, _o = obra
    pilar, viga = e.pilares[0], _viga(e, "V1")
    g = org.GrupoOrganizador("Frente", chaves=[pilar.id])
    e.grupos_3d.append(g)
    camadas = LayersDoEdificio(e)
    camadas.esquecer()
    assert camadas.estado.padrao and camadas.visivel(pilar.id)
    g.visivel, g.bloqueado = False, True
    camadas.esquecer()
    assert not camadas.visivel(pilar.id) and camadas.visivel(viga.id)
    assert "o grupo «Frente»" in camadas.recusa(cm.apagar(e, [pilar.id], propagar=True))
    assert not camadas.recusa(cm.alterar(e, viga.id, nome="V99"))
    assert not camadas.recusa(cm.alterar(e, g.id, bloqueado=False))                       # destravar o grupo sempre pode


# --- a escolha ----------------------------------------------------------------------------------------------------------
def test_so_o_escolhido_sai(obra):
    p, e, o = obra
    itens = md.inventario(o)
    pilar = next(x for x in itens if x.grupo == md.GRUPO_CONJUNTOS and e.pilares[0].id in x.elementos)
    chapas = [x.nome for x in itens if x.grupo == md.GRUPO_CHAPAS]
    e.vistas_desenho += [vd.da_regiao(e, (-1, -1), (7, 6)), vd.da_regiao(e, (5, -1), (13, 6))]
    e.vistas_desenho[0].nome, e.vistas_desenho[1].nome = "Região 1", "Região 2"
    docs, _ = md.documentos(e, p.criterios, md.Escolha(frozenset({e.vistas_desenho[1].id}), frozenset({pilar.nome, chapas[0]})))
    assert [d.nome for d in docs] == [pilar.nome, chapas[0], "Região 2"]
    todas, _ = md.documentos(e, p.criterios, md.Escolha(frozenset(), frozenset(chapas)))
    assert [d.nome for d in todas] == chapas


def test_tudo_marcado_e_a_estrutura_inteira(obra):
    p, e, o = obra
    inteira = md.documentos(e, p.criterios)[0]
    marcada = md.documentos(e, p.criterios, md.Escolha(desenhos=frozenset(x.nome for x in md.inventario(o))))[0]
    assert [(d.nome, len(d.objetos)) for d in inteira] == [(d.nome, len(d.objetos)) for d in marcada]


def test_escolher_de_novo_nao_apaga_os_outros(obra):
    p, e, _o = obra
    cm.aplicar(e, ed.estrutura_metalica(p, e).diferenca)
    antes = {d.nome for d in e.documentos}
    r = ed.estrutura_metalica(p, e, md.Escolha(desenhos=frozenset({next(iter(sorted(antes)))})))
    assert not r.diferenca.apagados or {d.objeto.nome for d in r.diferenca.apagados} <= {x.objeto.nome for x in r.diferenca.criados}


# --- as folhas ----------------------------------------------------------------------------------------------------------
def _gerar(p, e, nomes=None):
    r = gf.gerar(e, {gf.METALICAS}, None, p.criterios_pranchas, desenhos=nomes)
    e.folhas += r.novas
    cm.aplicar(e, r.diferenca)
    return r


def test_chapas_uma_por_folha_em_a4_e_o_resto_como_sempre(obra):
    p, e, o = obra
    n = sum(x.grupo == md.GRUPO_CHAPAS for x in md.inventario(o))
    p.criterios_pranchas.arranjo_metalicas = {mf.CHAPAS: ["individual", "A4"]}
    cm.aplicar(e, ed.estrutura_metalica(p, e).diferenca)
    r = _gerar(p, e)
    a4 = [f for f in r.novas if f.formato == "A4"]
    assert len(a4) == n and {f.formato for f in r.novas} == {"A4", p.criterios_pranchas.formato} and not r.nao_couberam
    docs = {d.id: d for d in e.documentos}
    for f in a4:
        vistas = [v for v in e.vistas_folha if v.folha_id == f.id]
        assert len(vistas) == 1 and docs[vistas[0].documento_id].nome in f.titulo
        assert not fl.conflitos_da_folha(e, f, p.criterios_pranchas)
    _na_folha_da_locacao(e, "Chumbador")


def _na_folha_da_locacao(e, comeco: str) -> None:
    """«O detalhe do chumbador fica junto com o detalhe da base na mesma folha da locação» (Eng. Rodrigo, 01/01/2027, AS.2z4)."""
    folha = {d.nome: v.folha_id for v in e.vistas_folha for d in e.documentos if d.id == v.documento_id}
    dela = [f for nome, f in folha.items() if nome.startswith(comeco)]
    assert dela and set(dela) == {folha["Locação dos pilares"]}


def test_ligacoes_varias_por_folha_a2(obra):
    p, e, _o = obra
    p.criterios_pranchas.arranjo_metalicas = {mf.LIGACOES: ["varias", "A2"]}
    cm.aplicar(e, ed.estrutura_metalica(p, e).diferenca)
    r = _gerar(p, e)
    de = {v.documento_id: next(f for f in e.folhas if f.id == v.folha_id) for v in e.vistas_folha}
    ligacoes = [d for d in e.documentos if d.nome.startswith("Detalhe")]
    assert ligacoes and {de[d.id].formato for d in ligacoes} == {"A2"} and not r.nao_couberam
    _na_folha_da_locacao(e, "Base")


def test_refazer_so_mexe_nas_folhas_nao_emitidas(obra):
    p, e, o = obra
    cm.aplicar(e, ed.estrutura_metalica(p, e).diferenca)
    _gerar(p, e)
    chapas = {x.nome for x in md.inventario(o) if x.grupo == md.GRUPO_CHAPAS}
    vistas, vazias = fm.nas_folhas(e, chapas)
    assert len(vistas) == len(chapas)
    com_outros = {v.folha_id for v in e.vistas_folha if v.id not in vistas}
    assert {f.id for f in vazias}.isdisjoint(com_outros)
    for f in e.folhas:
        f.revisao = 0
    assert fm.nas_folhas(e, chapas) == ([], [])


@pytest.mark.parametrize("formato, largura, altura", [("A4", 210.0, 297.0), ("A3", 420.0, 297.0)])
def test_folha_pequena_tem_faixa_no_pe(formato, largura, altura):
    from estructo.modelo.emissao import CONTEUDO_METALICA
    from estructo.modelo.pranchas import CriteriosPranchas
    papel = fl.papel(formato, CriteriosPranchas(), CONTEUDO_METALICA)
    lados = sorted((papel.largura, papel.altura))
    assert lados == sorted((largura, altura)) and papel.faixa
    for w, h in fm.espacos(formato, CriteriosPranchas()):
        assert 0 < w < papel.largura and 0 < h < papel.altura - 24.0                        # a faixa do carimbo tem 24 mm


def test_grupos_vistas_e_formatos_no_arquivo(obra, tmp_path):
    from estructo.modelo import arquivo
    p, e, _o = obra
    e.grupos_3d.append(org.GrupoOrganizador("Frente", chaves=[e.pilares[0].id], bloqueado=True))
    e.vistas_desenho.append(vd.VistaDesenho("Corte A", vd.CORTE, grupo_id=e.grupos_3d[0].id, escala=50, emitir=False))
    p.criterios_pranchas.arranjo_metalicas = {mf.CHAPAS: ["individual", "A4"]}
    arquivo.salvar(p, tmp_path / "x.estructo")
    lido = arquivo.abrir(tmp_path / "x.estructo")
    outro = lido.edificios[0]
    assert outro.vistas_desenho == e.vistas_desenho and outro.grupos_3d == e.grupos_3d
    assert fm.arranjo(lido.criterios_pranchas, mf.CHAPAS) == ("individual", "A4")


def test_angulo_da_ligacao_foge_das_vigas(obra):
    """No nó do canto P1, as vigas saem para +X e +Y: de NE elas tapam; de SO, não."""
    _p, e, o = obra
    no = next(x for x in o.lugares if x.tipo != vd.BASE and e.pilares[0].id in x.elementos)
    az, _el = mk.de_onde_olhar(no)
    assert math.cos(math.radians(az)) < 0 and math.sin(math.radians(az)) < 0
    assert no.onde in ("P1 com V3 e V1, nível +4,00", "P1 com V3 e V1, nível +7,00")        # o topo das vigas, que é o nível do pavimento
    assert np.allclose(no.ponto[:2], (0.0, 0.0), atol=250.0)


# --- o que a revisão achou ------------------------------------------------------------------------------------------------
def _em_folha(p, e, escolha=None):
    r = ed.estrutura_metalica(p, e, escolha)
    cm.aplicar(e, r.diferenca)
    return _gerar(p, e, frozenset(r.nomes) if escolha else None)


def test_atualizar_folhas_guarda_a_vista_desmarcada_ou_renomeada(obra):
    p, e, _o = obra
    v = vd.da_regiao(e, (-1.0, -1.0), (7.0, 6.0))
    v.nome, v.emitir = "Região", False
    e.vistas_desenho.append(v)
    _em_folha(p, e, md.Escolha(vistas=frozenset({v.id})))
    doc = e.documentos[0].id
    v.nome = "Canto da obra"
    for etapa in (ed.estrutura_metalica_nas_folhas, ed.estrutura_metalica):
        cm.aplicar(e, etapa(p, e).diferenca)
        meu = next(d for d in e.documentos if d.id == doc)
        assert meu.nome == "Canto da obra" and "CANTO DA OBRA" in _textos(meu) and any(x.documento_id == doc for x in e.vistas_folha)
    e.vistas_desenho.clear()                                                              # apagada a vista, o desenho sai
    cm.aplicar(e, ed.estrutura_metalica(p, e).diferenca)
    assert not any(d.id == doc for d in e.documentos)


def test_atualizar_folhas_depois_de_so_a_lista_nao_cria_a_obra_inteira(obra):
    p, e, _o = obra
    _em_folha(p, e, md.Escolha(desenhos=frozenset({md.LISTA})))
    antes = {d.nome for d in e.documentos}
    cm.aplicar(e, ed.estrutura_metalica_nas_folhas(p, e).diferenca)
    assert {d.nome for d in e.documentos} == antes
    cm.aplicar(e, ed.estrutura_metalica(p, e).diferenca)
    n = len(e.documentos)
    e.pilares[0].lances[0].perfil = "W 310 × 38,7"                                        # um conjunto novo entra na obra já detalhada
    cm.aplicar(e, ed.estrutura_metalica_nas_folhas(p, e).diferenca)
    assert len(e.documentos) > n


def test_refazer_conta_todos_os_desenhos_do_item(obra):
    p, e, _o = obra
    _em_folha(p, e)
    plantas = [d for d in e.documentos if d.aplicacao.get(mf.ITEM) == md.PLANTAS]
    assert len(plantas) == 3 == len(fm.nas_folhas(e, {md.PLANTAS})[0])                    # vigas do mezanino, vigas do topo e cobertura


def test_grupos_com_id_repetido_abrem_separados(obra, tmp_path):
    from estructo.modelo import arquivo, duplicar_edificio
    p, e, _o = obra
    e.grupos_3d.append(org.GrupoOrganizador("Frente", chaves=[e.pilares[0].id]))
    duplicar_edificio(p, e, "Cópia").grupos_3d[0].id = e.grupos_3d[0].id                  # como as versões anteriores gravavam
    arquivo.salvar(p, tmp_path / "x.estructo")
    a, b = arquivo.abrir(tmp_path / "x.estructo").edificios
    assert a.grupos_3d[0].id == e.grupos_3d[0].id != b.grupos_3d[0].id


def test_ligacoes_levam_o_nome_dos_nos(obra):
    """MET.28: o mesmo nome na lista, no detalhe e nas vistas criadas; o nó recortado pela caixa continua com o dele."""
    p, e, o = obra
    itens = [x.nome for x in md.inventario(o) if x.grupo == md.GRUPO_LIGACOES]
    nomes = [n for n in itens if n.startswith("DET. ")]
    assert nomes[0] == "DET. 01" and md.QUADRO in itens and {x.detalhe for x in o.lugares if x.no} == set(nomes)
    _em_folha(p, e, md.Escolha(desenhos=frozenset({"DET. 01"})))
    doc, = e.documentos
    assert any(t.startswith("DET. 01 (") for t in _textos(doc)) and len(fm.nas_folhas(e, {"DET. 01"})[0]) == 1
    lugar = next(x for x in o.lugares if x.no)
    x, y, _z = lugar.ponto / 1000
    for tipo in (vd.ELEVACAO, vd.PLANTA):
        v = vd.da_regiao(e, (x - 1.0, y - 1.0), (x + 1.0, y + 1.0), tipo)
        d, aviso = mk.documento(o.o, o.cena, v)
        assert d is not None, aviso
        assert any(lugar.detalhe.removeprefix("DET. ") in t for t in _textos(d) if t.startswith("DET. ")), tipo


def test_o_esquema_sai_da_folha_que_fica_sem_pilares(obra):
    """AS.2y2: refeitos só os pilares, a folha continua com os outros conjuntos e perde a «Localização», que mostraria pilares de outra folha."""
    from estructo.aplicacoes import metalica_pilar as mpl
    p, e, _o = obra
    cm.aplicar(e, ed.estrutura_metalica(p, e).diferenca)
    _gerar(p, e)
    esquemas = {d.id for d in e.documentos if mpl.NA_FOLHA in d.aplicacao}
    mistas = {v.folha_id for v in e.vistas_folha if v.documento_id in esquemas}
    ids, vazias = fm.nas_folhas(e, {d.nome for d in e.documentos if mpl.LOCALIZACAO in d.aplicacao})
    assert esquemas and not vazias and esquemas <= set(ids)
    cm.aplicar(e, cm.apagar(e, ids))
    assert mistas <= {v.folha_id for v in e.vistas_folha} and not any(mpl.NA_FOLHA in d.aplicacao for d in e.documentos)
