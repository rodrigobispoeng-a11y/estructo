"""AS.2: marcas fixas das peças de aço: numerar por comando, o que muda depois, prefixos, peça principal e comparação.

Contas à mão com o galpão da MET.20c: 6 pilares HP 250 × 62,0 de 7 m e 4 vigas W 310 × 38,7 de dois vãos de 6 m, ou 8 peças de viga.
"""
from __future__ import annotations

import copy

import pytest
from test_pecas_soldadas_met25 import _chapa, obra  # noqa: F401
from test_vistas_de_trabalho_met20c import _galpao

from estructo.aco import comparar_pecas as cp
from estructo.aco import fabricacao as fb
from estructo.aco import numeracao as nu
from estructo.aplicacoes import lancar_pecas as lp
from estructo.aplicacoes import numerar_pecas as np_
from estructo.aplicacoes import pecas_e_conjuntos as pc
from estructo.modelo import Criterio, duplicar_edificio
from estructo.modelo import arquivo_provisorio as ap
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import marcas_fixas as mf
from estructo.modelo import pecas_soldadas as ps


@pytest.fixture
def numerado():
    p, e = _galpao()
    h = cm.Historico(p)
    h.executar(np_.numerar(e))
    return p, e, h


def _linhas(e, criterios=()):
    return {x.marca: x for x in np_.linhas(e, criterios)}


def _pecas(e, criterios=()):
    """{marca: nomes das peças}, só pilares e vigas."""
    return {m.marca: sorted(x.nome for x in m.pecas) for m in fb.fabricacao(e, criterios).marcas}


def _alongar(e, viga, ponta):
    """O último trecho da viga passa a acabar em `ponta`; o pilar da ponta vai junto."""
    antigo = viga.pontos[-1]
    for q in e.pilares:
        if (q.x, q.y) == antigo:
            q.x, q.y = ponta
    for pav in e.pavimentos:
        for v in pav.vigas:
            v.pontos = [ponta if x == antigo else x for x in v.pontos]


# --- numerar ------------------------------------------------------------------------------------------------------------
def test_numerar_guarda_as_marcas_que_a_lista_mostra():
    p, e = _galpao()
    antes = _pecas(e)
    assert {x.situacao for x in np_.linhas(e)} == {nu.SEM_MARCA}
    h = cm.Historico(p)
    h.executar(np_.numerar(e))
    assert _pecas(e) == antes and {x.situacao for x in np_.linhas(e)} == {nu.FIXA}
    [n] = e.numeracao_metalica
    assert {m.marca: len(m.pecas) for m in n.marcas if m.classe == mf.PECA} == {"PM.1": 6, "VM.1": 8}
    with pytest.raises(cm.ComandoRecusado, match="em dia"):
        np_.numerar(e)
    h.desfazer()
    assert not e.numeracao_metalica and _pecas(e) == antes


def test_sem_aco_nao_ha_o_que_numerar():
    _p, e = _galpao()
    e.pilares.clear()
    for pav in e.pavimentos:
        pav.vigas.clear()
    with pytest.raises(cm.ComandoRecusado, match="não há peças"):
        np_.numerar(e)


def test_mudar_uma_peca_nao_renumera_as_outras(numerado):
    """A V1 do mezanino, a primeira da lista, ganha outro perfil: sem marcas fixas ela viraria a VM.1 e as outras, a VM.2."""
    _p, e, h = numerado
    v1 = e.pavimentos[1].vigas[0]
    h.executar(cm.alterar(e, v1.id, perfil="W 310 × 52,0"))
    solta = copy.deepcopy(e)
    solta.numeracao_metalica.clear()
    assert len(_pecas(solta)["VM.1"]) == 2                         # como era: a mudada toma o número das outras
    x = _linhas(e)
    assert x["VM.1"].quantidade == 6 and x["VM.1"].situacao == nu.FIXA and x["VM.1"].mudanca == "Quantidade: 8 → 6"
    assert x["VM.2"].quantidade == 2 and x["VM.2"].situacao == nu.SEM_MARCA
    assert x["VM.2"].mudanca.startswith("Era VM.1. Perfil principal: W 310 × 38,7 → W 310 × 52,0")
    avisos = " ".join(fb.fabricacao(e).avisos)
    assert "VM.2 (era VM.1)" in avisos and "VM.1 (de 8 para 6)" in avisos
    h.executar(np_.numerar(e))
    assert {x.situacao for x in np_.linhas(e)} == {nu.FIXA} and _linhas(e)["VM.2"].quantidade == 2


def test_todas_as_pecas_da_marca_revistas_ficam_com_ela(numerado):
    _p, e, h = numerado
    for pav in e.pavimentos[1:]:
        for v in pav.vigas:
            h.executar(cm.alterar(e, v.id, perfil="W 310 × 52,0"))
    x = _linhas(e)["VM.1"]
    assert (x.situacao, x.quantidade) == (nu.MUDOU, 8) and "W 310 × 38,7 → W 310 × 52,0" in x.mudanca
    assert "reveja as pranchas já emitidas: VM.1" in " ".join(fb.fabricacao(e).avisos)
    h.executar(np_.numerar(e))
    assert _linhas(e)["VM.1"].situacao == nu.FIXA and "VM.2" not in _linhas(e)


def test_numero_usado_nao_volta_para_outra_peca(numerado):
    _p, e, h = numerado
    ids = [v.id for pav in e.pavimentos[1:] for v in pav.vigas]
    h.executar(cm.alterar(e, ids[0], perfil="W 310 × 52,0"))
    h.executar(np_.numerar(e))                                    # VM.2 existe
    h.executar(cm.alterar(e, ids[0], perfil="W 310 × 38,7"))      # e deixa de existir
    assert _linhas(e)["VM.1"].quantidade == 8 and _linhas(e)["VM.2"].situacao == np_.FORA
    h.executar(np_.numerar(e))
    h.executar(cm.alterar(e, ids[1], perfil="W 200 × 15,0"))
    x = _linhas(e)
    assert x["VM.3"].quantidade == 2 and x["VM.2"].situacao == np_.FORA
    h.executar(cm.alterar(e, ids[1], perfil="W 310 × 52,0"))      # a mesma forma da aposentada volta a ter a marca dela
    assert _linhas(e)["VM.2"].situacao == nu.FIXA


def test_peca_nova_igual_entra_na_marca_e_a_diferente_ganha_numero(numerado):
    _p, e, h = numerado
    nova = el.Viga(nome="V9", pontos=[(0.0, 0.0), (0.0, 5.0)], perfil="W 200 × 15,0")
    h.executar(cm.criar(e, nova, e.pavimentos[1].id))
    x = _linhas(e)
    # a V9 chega nas mesas do P1 e do P4: as duas vigas da alma encurtam e ganham chapa simples; as outras seis não mudam de marca
    assert (x["VM.1"].quantidade, x["VM.2"].quantidade, x["VM.3"].quantidade) == (6, 2, 1) and x["PM.1"].quantidade == 4
    assert x["VM.2"].mudanca.startswith("Era VM.1") and x["VM.3"].mudanca == "Peça nova"
    h.executar(np_.numerar(e))
    h.desfazer()
    h.desfazer()                                                  # sem a V9, tudo como estava numerado
    assert {i.situacao for i in np_.linhas(e)} == {nu.FIXA} and _linhas(e)["VM.1"].quantidade == 8


def test_renumerar_do_zero_volta_a_ordem_do_modelo(numerado):
    _p, e, h = numerado
    h.executar(cm.alterar(e, e.pavimentos[1].vigas[0].id, perfil="W 310 × 52,0"))
    h.executar(np_.numerar(e, do_zero=True))
    x = _linhas(e)
    assert x["VM.1"].quantidade == 2 and x["VM.2"].quantidade == 6 and {i.situacao for i in x.values()} == {nu.FIXA}


# --- arquivo e cópias ---------------------------------------------------------------------------------------------------
def test_marcas_vao_e_voltam_no_projeto(numerado, tmp_path):
    p, e, h = numerado
    h.executar(cm.alterar(e, e.pavimentos[1].vigas[0].id, perfil="W 310 × 52,0"))
    antes = np_.linhas(e)
    ap.salvar(p, tmp_path / "a.estructo")
    lido = ap.abrir(tmp_path / "a.estructo")
    lido = lido[0] if isinstance(lido, tuple) else lido
    assert np_.linhas(lido.edificios[0]) == antes


def test_copia_do_edificio_leva_as_marcas(numerado):
    p, e, _h = numerado
    novo = duplicar_edificio(p, e, "Cópia")
    assert novo.pilares[0].id != e.pilares[0].id
    assert {x.situacao for x in np_.linhas(novo)} == {nu.FIXA} and not any(x.mudanca for x in np_.linhas(novo))


# --- prefixos -----------------------------------------------------------------------------------------------------------
def test_prefixo_por_funcao(numerado):
    p, e, h = numerado
    p.criterios = [Criterio("metalicas_prefixo_viga", "V-")]
    assert set(_pecas(e, p.criterios)) == {"PM.1", "VM.1"}          # numerada: o prefixo novo só vale para número novo
    h.executar(cm.alterar(e, e.pavimentos[1].vigas[0].id, perfil="W 310 × 52,0"))
    assert set(_pecas(e, p.criterios)) == {"PM.1", "PM.2", "VM.1", "V-1"}      # a viga mais pesada muda a furação dos três pilares dela
    h.executar(np_.numerar(e, p.criterios, do_zero=True))
    assert set(_pecas(e, p.criterios)) == {"PM.1", "PM.2", "V-1", "V-2"}


@pytest.mark.parametrize("ruim", ["V 1", "V2", "PILARGRANDE"])
def test_prefixo_fora_do_padrao_avisa_e_usa_o_do_programa(ruim):
    _p, e = _galpao()
    f = fb.fabricacao(e, [Criterio("metalicas_prefixo_viga", ruim)])
    assert any("fora do padrão" in a for a in f.avisos) and any(m.marca == "VM.1" for m in f.marcas)


def test_mesmo_prefixo_em_duas_funcoes_nao_repete_marca():
    _p, e = _galpao()
    assert set(_pecas(e, [Criterio("metalicas_prefixo_viga", "A"), Criterio("metalicas_prefixo_pilar", "A")])) == {"A1", "A2"}
    f = fb.fabricacao(e, [Criterio("metalicas_prefixo_chapa_topo", "PL")])
    assert not {m.marca for m in f.marcas} & set(f.chapas.values())            # nem entre a peça e a chapa


# --- conjuntos soldados e chapas ------------------------------------------------------------------------------------------
def test_soldar_chapa_num_pilar_so_muda_a_marca_dele(obra):  # noqa: F811
    _p, e, h, _v = obra
    h.executar(np_.numerar(e))
    _chapa(obra, (-0.1, 1.0), (0.1, 1.3), espessura=12.5, onde=lp.FACE_DA_FRENTE)
    x = _linhas(e)
    assert x["PM.1"].quantidade == 5 and x["PM.2"].quantidade == 1 and "Chapa a mais na segunda" in x["PM.2"].mudanca
    assert "Ch 200 × 300 × 12,5" in x["PM.2"].mudanca or "Ch 300 × 200 × 12,5" in x["PM.2"].mudanca
    assert x["ch1"].situacao == nu.SEM_MARCA


def test_peca_principal_escolhida_da_a_marca_do_conjunto(obra):  # noqa: F811
    _p, e, h, _v = obra
    c = _chapa(obra, (-0.1, 1.0), (0.1, 1.3), espessura=12.5, onde=lp.FACE_DA_FRENTE)
    pilar = e.pilares[0]
    h.executar(np_.numerar(e))
    assert [(i, p) for i, _t, p in np_.pecas_do_conjunto(e, c.id)] == [(pilar.id, True), (c.id, False)]
    with pytest.raises(cm.ComandoRecusado, match="já é a peça principal"):
        np_.trocar_principal(e, pilar.id)
    with pytest.raises(cm.ComandoRecusado, match="não está soldada"):
        np_.trocar_principal(e, e.pilares[1].id)
    h.executar(np_.trocar_principal(e, c.id))
    x = _linhas(e)
    assert c.id in x["CJ.1"].ids and x["CJ.1"].situacao == nu.SEM_MARCA and x["PM.1"].quantidade == 5
    h.executar(np_.numerar(e, do_zero=True))
    assert ps.conjunto_da(e, c.id).principal == c.id              # renumerar não desfaz a escolha
    h.executar(np_.trocar_principal(e, pilar.id))
    assert not any(k.startswith("CJ") and v.quantidade for k, v in _linhas(e).items())


def test_a_principal_vale_para_todos_os_conjuntos_iguais(obra):  # noqa: F811
    _p, e, h, _v = obra
    chapas = [_chapa(obra, (x - 0.1, 1.0), (x + 0.1, 1.3), espessura=12.5, onde=lp.FACE_DA_FRENTE) for x in (0.0, 12.0)]
    assert [x.quantidade for x in np_.linhas(e) if chapas[0].id in x.ids and x.classe == mf.PECA] == [2]
    h.executar(np_.trocar_principal(e, chapas[0].id))
    assert sorted(c.principal for c in ps.conjuntos(e)) == sorted(c.id for c in chapas)
    assert [x.quantidade for x in np_.linhas(e) if chapas[0].id in x.ids and x.classe == mf.PECA] == [2]


def test_a_principal_vai_na_copia_e_acaba_quando_a_peca_se_separa(obra):  # noqa: F811
    _p, e, h, _v = obra
    c = _chapa(obra, (-0.1, 1.0), (0.1, 1.3), espessura=12.5, onde=lp.FACE_DA_FRENTE)
    pilar = e.pilares[0]
    h.executar(np_.trocar_principal(e, c.id))
    h.executar(cm.copiar(e, [pilar.id, c.id, e.soldas_metalicas[0].id], 0.0, 30.0))
    copia = e.chapas_metalicas[-1]
    assert copia.id != c.id and ps.conjunto_da(e, copia.id).principal == copia.id
    h.executar(ps.separar(e, [c.id]))
    h.executar(ps.soldar(e, pilar.id, [c.id]))
    assert ps.conjunto_da(e, c.id).principal == pilar.id


def test_mudar_uma_tesoura_nao_mexe_nas_iguais():
    """Quatro tesouras de uma macro, a 1 e a 3 com as chapas de nó do contraventamento de um lado e a 2 e a 4 com as do outro (MET.22b): a barra trocada na
    segunda tira só ela da marca, e escolher a linha pega só as barras dela."""
    from test_macros_metalicas_met20d import _completo
    p, e, *_x = _completo()
    h = cm.Historico(p)
    h.executar(np_.numerar(e))
    t = e.conjuntos_metalicos[0]
    da1, da2 = ({i for k, i in t.barras.items() if k.startswith(r)} for r in ("1|", "2|"))
    h.executar(cm.alterar(e, sorted(da2)[0], perfil="W 200 × 15,0"))
    x = _linhas(e)
    assert [x[f"TS.{k}"].quantidade for k in (1, 2, 3)] == [2, 1, 1] and set(x["TS.3"].ids) == da2 and da1 < set(x["TS.1"].ids)
    assert np_.comparar(e, sorted(da1)[0], sorted(da2)[0])
    chapa = ps.ChapaMetalica("X", origem=next(b for b in e.barras_metalicas if b.id in da1).inicio, espessura=10.0)
    h.executar(cm.criar(e, chapa))
    h.executar(ps.soldar(e, sorted(da1)[0], [chapa.id]))
    with pytest.raises(cm.ComandoRecusado, match="treliça"):
        np_.trocar_principal(e, chapa.id)


def test_marca_do_arquivo_ifc_nao_se_da_a_outra_peca(tmp_path):
    """A V1 lida do arquivo é VM.1. Mudada, ela volta aos critérios; o VM.1 fica reservado para quando ela voltar."""
    import ifc_metalico_sintetico as si

    from estructo.bim import leitura_aco_ifc as la
    from estructo.modelo import Obra, Projeto
    si.gravar(str(tmp_path / "a.ifc"))
    e, _avisos = la.edificio(str(tmp_path / "a.ifc"), "P", nivel=100.0)
    h = cm.Historico(Projeto(obra=Obra("T"), edificios=[e]))
    v1, perfil = e.pavimentos[1].vigas[0], e.pavimentos[1].vigas[0].perfil
    h.executar(cm.criar(e, el.Viga(nome="V9", pontos=[(0.0, 8.0), (5.0, 8.0)], perfil="W 200 × 15,0"), e.pavimentos[1].id))
    e.pavimentos[1].vigas.reverse()
    h.executar(cm.alterar(e, v1.id, perfil="W 360 × 44,6"))
    h.executar(np_.numerar(e))
    h.executar(cm.alterar(e, v1.id, perfil=perfil))
    marcas = [m.marca for m in fb.fabricacao(e).marcas]
    assert len(marcas) == len(set(marcas)) and "VM.1" in marcas


def test_medida_em_meio_milimetro_agrupa_igual():
    """Barras de 5.000,3 e 5.000,4 mm são a mesma peça; 6.000,5 mm com ruído da conta também não se divide."""
    from estructo.modelo import barras_metalicas as bm
    _p, e = _galpao()
    for k, c in enumerate((5.0003, 5.0004, 6.0005, 6.0005 + 1e-10, 6.0005 - 1e-10)):
        e.barras_metalicas.append(bm.BarraMetalica(f"B{k}", inicio=(0.0, 20.0 + k, 1.0), fim=(c, 20.0 + k, 1.0), perfil="W 200 × 15,0"))
    assert [m.quantidade for m in fb.fabricacao(e).barras] == [2, 3]


def test_quadro_prancha_e_cnc_dao_a_mesma_marca(numerado):
    from estructo.aplicacoes import exportar_cnc as xc
    from estructo.desenho import etapas_detalhamento as etapas
    p, e, h = numerado
    h.executar(cm.alterar(e, e.pavimentos[1].vigas[0].id, perfil="W 310 × 52,0"))
    h.executar(np_.numerar(e))
    q = pc.quadro(e)
    assert {i.marca: i.quantidade for i in q.grupos[pc.CONJUNTOS]} == {"PM.1": 3, "PM.2": 3, "VM.1": 6, "VM.2": 2}
    cm.aplicar(e, etapas.estrutura_metalica(p, e).diferenca)
    nomes = " ".join(d.nome for d in e.documentos)
    assert "VM.1" in nomes and "VM.2" in nomes
    # no CNC, o perfil de cada conjunto tem a marca dele (AS.2w); os de PM.1 e PM.2 têm furos diferentes, das duas vigas
    assert {tuple(x.conjuntos): x.quantidade for x in xc.linhas(e) if not x.chapa} == {("PM.1",): 3, ("PM.2",): 3, ("VM.1",): 6, ("VM.2",): 2}


# --- comparar -----------------------------------------------------------------------------------------------------------
def _diferencas(e, a, b):
    return {d.o_que: (d.a, d.b) for d in np_.comparar(e, a, b)}


def test_pecas_iguais_nao_tem_diferenca():
    _p, e = _galpao()
    assert np_.comparar(e, e.pilares[0].id, e.pilares[5].id) == []


def test_comparar_diz_o_perfil_e_o_peso():
    """38,7 e 52,0 kg/m; as chapas de topo mudam com o perfil."""
    p, e = _galpao()
    a, b = e.pavimentos[1].vigas
    cm.Historico(p).executar(cm.alterar(e, b.id, perfil="W 310 × 52,0"))
    d = _diferencas(e, a.id, b.id)
    assert d["Perfil principal"] == ("W 310 × 38,7", "W 310 × 52,0") and "Peso" in d and "Comprimento" not in d


def test_comparar_comprimento_nao_acusa_as_chapas_da_outra_ponta():
    """O último vão da V2 vai de 6 para 7 m: 1.000 mm a mais e 38,7 kg; a chapa de topo da ponta anda junto e não é diferença."""
    _p, e = _galpao()
    viga = e.pavimentos[1].vigas[1]
    _alongar(e, viga, (13.0, 5.0))
    f = {x.quantidade: x.ficha for x in np_.linhas(e) if x.funcao == "Viga"}
    d = {x.o_que: (x.a, x.b) for x in cp.comparar(f[6], f[2])}
    assert set(d) == {"Comprimento", "Peso"} and d["Comprimento"] == ("5.957,5 mm", "6.957,5 mm")
    assert f[2]["peso"] - f[6]["peso"] == pytest.approx(38.7, abs=0.2)


def test_comparar_acha_a_chapa_movida_e_a_espessura(obra):  # noqa: F811
    _p, e, _h, _v = obra
    for x, z, t in ((0.0, 1.0, 12.5), (6.0, 1.05, 12.5), (12.0, 1.0, 16.0)):
        _chapa(obra, (x - 0.1, z), (x + 0.1, z + 0.3), espessura=t, onde=lp.FACE_DA_FRENTE)
    a, b, c = (q.id for q in e.pilares[:3])
    movida = _diferencas(e, a, b)
    [chave] = [k for k in movida if k.startswith("Posição: Ch")]
    assert len(movida) == 1 and all("mm do começo" in v for v in movida[chave])
    grossa = _diferencas(e, a, c)                                # 200 × 300 × 3,5 mm de aço: 1,65 kg
    assert any("12,5" in v[0] and "16" in v[1] for v in grossa.values()) and set(map(type, grossa.values())) == {tuple} and "Peso" in grossa


def test_comparar_a_peca_virada_nao_acusa_nada():
    """A mesma peça montada ao contrário: s trocado de ponta e u de lado."""
    _p, e = _galpao()
    f = next(x.ficha for x in np_.linhas(e) if x.funcao == "Viga")
    outra = copy.deepcopy(f)
    outra["partes"] = cp._virada(f["partes"], (-1, -1, 1))
    outra["partes"][1:] = reversed(outra["partes"][1:])
    assert cp.comparar(f, outra) == []


def test_comparar_contorno_de_mesma_caixa(obra):  # noqa: F811
    """Dois cantos cortados em lugares diferentes, com a mesma largura e altura."""
    _p, e, _h, _v = obra
    for x in (0.0, 6.0):
        _chapa(obra, (x - 0.1, 1.0), (x + 0.1, 1.3), espessura=12.5, onde=lp.FACE_DA_FRENTE)
    a, b = e.chapas_metalicas
    a.contorno, b.contorno = [(0, 0), (0.2, 0), (0.2, 0.2), (0.1, 0.3), (0, 0.3)], [(0, 0), (0.2, 0), (0.2, 0.1), (0.15, 0.3), (0, 0.3)]
    f = [x.ficha for x in np_.linhas(e) if x.funcao == "Chapa"]
    assert [d.o_que for d in cp.comparar(*f)] == ["Contorno"]


def test_soldar_nao_acusa_as_soldas_que_ja_havia(obra):  # noqa: F811
    _p, e, h, _v = obra
    h.executar(np_.numerar(e))
    _chapa(obra, (2.0, 3.75), (2.2, 3.95), espessura=12.5, onde=lp.FACE_DA_FRENTE)
    x = next(i for i in np_.linhas(e) if i.funcao == "Viga" and i.situacao == nu.SEM_MARCA)
    [d] = [d for d in cp.comparar(_linhas(e)["VM.1"].ficha, x.ficha) if d.o_que == "Soldas"]
    assert d.a == cp.SO_AQUI and d.b.startswith("1× Ch") and "12,5" in d.b


def test_ficha_vai_ao_arquivo_como_numeros_simples(obra):  # noqa: F811
    import json
    _p, e, _h, _v = obra
    _chapa(obra, (-0.1, 1.0), (0.1, 1.3), espessura=12.5, onde=lp.FACE_DA_FRENTE)
    for x in np_.linhas(e):
        assert json.loads(json.dumps(x.ficha)) == x.ficha


def test_comandos_da_ia(obra):  # noqa: F811
    from estructo.aplicacao import catalogo as cat
    _p, e, h, _v = obra
    c = _chapa(obra, (-0.1, 1.0), (0.1, 1.3), espessura=12.5, onde=lp.FACE_DA_FRENTE)
    h.executar(cat.CATALOGO["numerar_pecas"].funcao(e))
    assert e.numeracao_metalica
    h.executar(cat.CATALOGO["escolher_peca_principal"].funcao(e, c.id))
    assert ps.conjunto_da(e, c.id).principal == c.id


# --- a tela -------------------------------------------------------------------------------------------------------------
def test_aba_das_marcas(qapp, obra, monkeypatch):  # noqa: F811
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication, QMessageBox

    from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos
    p, e, h, _v = obra
    c = _chapa(obra, (-0.1, 1.0), (0.1, 1.3), espessura=12.5, onde=lp.FACE_DA_FRENTE)
    j = JanelaPecasEConjuntos(p, e, lambda d: (h.executar(d), True)[1], None, [c.id], marcas=True)
    m = j.marcas
    assert j.abas.currentWidget() is m and [x.marca for x in m.escolhidas()] == ["PM.2"] and "provisórias" in m.lembrete.text()
    assert m.numerar() and "em dia" in m.lembrete.text() and j.abas.tabText(2) == "Marcas"
    assert not m.numerar() and "em dia" in m.lembrete.text()
    m.escolher([c.id])
    menu = m.menu_principal()
    assert [a.isChecked() for a in menu.actions()] == [True, False]
    h.executar(cm.alterar(e, e.pavimentos[1].vigas[0].id, perfil="W 310 × 52,0"))
    j.acompanhar(lambda: 1)
    j.versao = lambda: 2
    monkeypatch.setattr(j, "isActiveWindow", lambda: True)
    QApplication.sendEvent(j, QEvent(QEvent.Type.ActivationChange))       # voltou à janela com o modelo mudado
    assert "a rever)" in j.abas.tabText(2) and m.linhas[0].situacao == nu.MUDOU
    m.tabela.clearSelection()
    m.escolher([e.pilares[0].id, e.pilares[1].id])
    d = m.comparar()
    assert d.tabela.rowCount() == len(d.diferencas) > 0
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.No)
    assert not m.renumerar()
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    assert m.renumerar() and "em dia" in m.lembrete.text()
