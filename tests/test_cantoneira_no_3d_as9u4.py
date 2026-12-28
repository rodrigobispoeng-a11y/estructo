"""AS.9u4: a cantoneira do contorno dos vãos da cobertura no 3D, nas folhas e na lista (D-4042).

Oráculos à mão, com Ue 200 × 75 × 25 × 2,65 e a cantoneira de `test_ligacao_requadro_as9u`: 140 mm de altura, 70 mm no apoio; na peça, 152,35 mm pelo lado aberto
(72,35 da mesa + 10 de folga + 40 até o furo + 30 de borda) e 80 mm pelas costas (10 + 40 + 30). Parafusos a 80 mm um do outro e, no apoio, a 40 mm da alma da peça."""
import copy
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aplicacoes import importar_cantoneiras as ic
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_nos as mn
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from tests.test_aberturas_cobertura_as9d import VAO, _com_vao, _das
from tests.test_ligacao_requadro_as9u import _verificador

ACO = 7850.0


@pytest.fixture(scope="module")
def obra():
    p, e, _t, c = _com_vao(VAO)
    resultado = _verificador(p, e).resultado()
    r = ic.importar(e, resultado)
    cm.aplicar(e, r.diferenca)
    return p, e, c, resultado, r


def _da(e, nome):
    return next(m for m in e.ligacoes_metalicas if m.pecas[0] == nome)


def _chapa(e, m):
    return next(c for c in e.chapas_metalicas if c.id in m.criadas.values())


def _dobrada(**muda):
    campos = {"origem": (0.0, 0.0, 0.0), "u": (1.0, 0.0, 0.0), "v": (0.0, 1.0, 0.0), "contorno": [(0.0, 0.0), (0.08, 0.0), (0.08, 0.14), (0.0, 0.14)], "espessura": 4.75,
              "posicao": ps.FRENTE, "aba": 0.07}
    return ps.ChapaMetalica("CH", **{**campos, **muda})


# --- a chapa dobrada ------------------------------------------------------------------------------------------------
def test_a_chapa_dobrada_desenvolvida_a_mao():
    """Canto vivo: 80 + 70 − 4,75 = 145,25 mm, por 140 mm."""
    c = _dobrada()
    assert c.area == pytest.approx(0.14525 * 0.140) and c.descricao == "L 80 × 70 × 140 × 4,75"
    outra = c.outra_aba
    assert outra.u == (0.0, 0.0, 1.0) and max(x for x, _y in outra.contorno) == 0.07 and not outra.aba


@pytest.mark.parametrize("muda", [{"posicao": ps.CENTRADA}, {"aba": 0.004}, {"aba": "x"}, {"contorno": [(0.01, 0.0), (0.08, 0.0), (0.08, 0.14), (0.01, 0.14)]},
                                  {"contorno": [(0.0, 0.0), (0.08, 0.0), (0.0, 0.14)]}])
def test_a_dobra_que_nao_fecha_e_recusada(muda):
    assert any(campo == "aba" for campo, _m in ps._erros_da_chapa(_dobrada(**muda)))
    assert not list(ps._erros_da_chapa(_dobrada()))


# --- o modelo -------------------------------------------------------------------------------------------------------
def test_cada_ponta_ganha_a_cantoneira_do_calculo(obra):
    """Dez pontas no vão: quatro dos dois barrotes, quatro das duas travessas e duas da terça cortada."""
    _p, e, _c, resultado, r = obra
    assert r.lugares == 10 and not r.fora and not r.em_dia
    assert len(e.ligacoes_metalicas) == len(e.chapas_metalicas) == 10 and all(m.tipo == lgm.CANTONEIRA and not m.problema for m in e.ligacoes_metalicas)
    assert {tuple(m.pecas[:2]) for m in e.ligacoes_metalicas} == {(q, a) for x in resultado.ligacoes for q, a, _c in x.lugares}
    assert sorted({c.descricao for c in e.chapas_metalicas}) == ["L 152,4 × 70 × 140 × 4,75", "L 80 × 70 × 140 × 4,75"]
    assert sum(len(g.lugares) for g in e.parafusos_metalicos) == 40


def test_os_parafusos_ficam_onde_a_conta_os_poe(obra):
    """Aba na peça: 80 mm entre parafusos, na altura do meio do perfil, e a 50 ou 122,35 mm da alma do apoio; aba no apoio, a 40 mm da face da alma da peça."""
    _p, e, c, _r, _i = obra
    for m in e.ligacoes_metalicas:
        chapa = _chapa(e, m)
        na_peca, no_apoio = (next(g for g in e.parafusos_metalicos if g.id == m.criadas[k]) for k in sorted(m.criadas, reverse=True) if k[:2] in ("PF", "PA"))
        largura = max(x for x, _y in chapa.contorno)
        for g, plano, distancia in ((na_peca, chapa, largura - 0.030), (no_apoio, chapa.outra_aba, 0.040)):
            assert [plano.no_plano(q)[0] for q in g.lugares] == pytest.approx([distancia] * 2, abs=1e-6)
            assert np.linalg.norm(np.subtract(*g.lugares)) == pytest.approx(0.080)
        assert min(abs(largura - 0.15235), abs(largura - 0.080)) < 1e-6


def test_a_peca_para_a_dez_milimetros_do_apoio(obra):
    """Barrote entre as terças de x = 1,50 e 4,50 m, na cobertura de 10 %: 3000 × √1,01 = 3014,96 mm entre os meios das almas; menos uma alma (2,65), a mesa do lado aberto
    (72,35) e as duas folgas: 2919,96 mm. Travessa de 2 m entre os barrotes: 2000 − 95 = 1905 mm."""
    _p, e, c, _r, _i = obra
    b = _das(e, c)
    for nome, comprimento in (("B1", 2.91996), ("B2", 2.91996), ("T1", 1.905), ("T2", 1.905)):
        meus = [q for q in pa.prismas(e) if q.id == b[nome].id]
        de, ate = min(q.s0 for q in meus), max(q.s1 for q in meus)
        cortes = [k for m in e.ligacoes_metalicas if m.pecas[0] == b[nome].id for k in m.criadas]
        assert cortes and (ate - de) == pytest.approx(comprimento, abs=2e-4), nome


def test_nenhuma_cantoneira_entra_em_outra_peca(obra):
    _p, e, _c, _r, _i = obra
    from shapely.geometry import Point, Polygon
    todos = pa.prismas(e)
    ids = {c.id for c in e.chapas_metalicas}
    for a in (x for x in todos if x.id in ids):
        xs, ys = zip(*a.secao)
        dentro = Polygon(a.secao)
        pontos = [a.origem + a.R @ np.array([s, u, w]) for s in np.linspace(a.s0 + 0.002, a.s1 - 0.002, 8) for u in np.arange(min(xs) + 0.001, max(xs), 0.003)
                  for w in np.arange(min(ys) + 0.001, max(ys), 0.003) if dentro.contains(Point(u, w))]
        assert pontos
        for b in todos:
            if b.id != a.id:
                corpo = b.poligono.buffer(-1e-4)
                assert not any(b.s0 < s < b.s1 and corpo.contains(Point(u, w)) for s, u, w in map(b.local, pontos)), b.nome


def test_importar_de_novo_nao_muda_nada_e_a_mexida_a_mao_volta_a_conta(obra):
    p, e, _c, resultado, _i = obra
    r = ic.importar(e, resultado)
    assert r.diferenca is None and len(r.em_dia) == 10
    e = copy.deepcopy(e)
    m = e.ligacoes_metalicas[0]
    m.parametros["espessura"] = 8.0
    r = ic.importar(e, resultado)
    assert r.ligacoes == [m.nome] and len(r.em_dia) == 9
    cm.aplicar(e, r.diferenca)
    assert len(e.ligacoes_metalicas) == 10 and {c.espessura for c in e.chapas_metalicas} == {4.75}


def test_a_que_nao_atende_fica_de_fora_com_o_motivo(obra):
    _p, _e, _c, resultado, _i = obra
    _q, limpo, _t, _v = _com_vao(VAO)
    ruim = SimpleNamespace(ligacoes=[SimpleNamespace(nome=x.nome, ok=False, motivo="", lugares=x.lugares, parafuso=x.parafuso) for x in resultado.ligacoes])
    r = ic.importar(limpo, ruim)
    assert r.diferenca is None and r.fora == [(nome, ic.NAO_ATENDE) for nome in dict.fromkeys(x.nome for x in resultado.ligacoes)]


def test_a_que_deixou_de_atender_e_dita_pelo_nome(obra):
    _p, e, _c, resultado, _i = obra
    ruim = SimpleNamespace(ligacoes=[SimpleNamespace(nome=x.nome, ok=False, motivo="", lugares=x.lugares, parafuso=x.parafuso) for x in resultado.ligacoes])
    r = ic.importar(e, ruim)
    assert r.diferenca is None and sorted(r.antigas) == sorted(m.nome for m in e.ligacoes_metalicas) and len(r.fora) == len(set(r.fora))


@pytest.mark.parametrize("copia", [False, True])
def test_no_edificio_espelhado_cada_parafuso_continua_prendendo_a_cantoneira_e_a_alma(obra, copia):
    from estructo.aplicacao import catalogo as ct
    _p, e, _c, _r, _i = obra
    e = copy.deepcopy(e)
    ids = [b.id for b in e.barras_metalicas] + [x.id for x in e.pilares] + [v.id for q in e.pavimentos for v in q.vigas]
    cm.aplicar(e, ct.espelhar(e, ids, [20.0, 0.0], [20.0, 10.0], apagar_originais=not copia))
    assert len(e.ligacoes_metalicas) == (20 if copia else 10) and not any(m.problema for m in e.ligacoes_metalicas)
    prismas = pa.prismas(e)
    from shapely.geometry import Point
    for m in e.ligacoes_metalicas:
        chapa = _chapa(e, m)
        for k, aba, peca in (("PF", chapa, m.pecas[0]), ("PA", chapa.outra_aba, m.pecas[1])):
            g = next(g for g in e.parafusos_metalicos if g.id == next(v for c, v in m.criadas.items() if c.startswith(k)))
            assert len(pa.furos_dos_parafusos(e, aba)) == 2
            for q in g.lugares:                                             # 7,4 mm de aperto: a chapa de 4,75 e a alma de 2,65
                passo = [np.array(q) + s * 0.0005 * np.array(g.direcao) for s in range(-20, 21)]
                assert any(w.s0 < x[0] < w.s1 and w.poligono.contains(Point(x[1], x[2])) for w in prismas if w.id == peca for x in map(w.local, passo))


def test_salvar_e_abrir_guarda_a_dobra(obra, tmp_path):
    from estructo.modelo import arquivo_provisorio as ap
    p, e, _c, _r, _i = obra
    ap.salvar(p, tmp_path / "x.estructo")
    lido = ap.abrir(tmp_path / "x.estructo")
    lido = (lido[0] if isinstance(lido, tuple) else lido).edificios[0]
    assert [(c.nome, c.aba, c.posicao) for c in lido.chapas_metalicas] == [(c.nome, c.aba, c.posicao) for c in e.chapas_metalicas]


# --- fabricação e folhas --------------------------------------------------------------------------------------------
def test_a_chapa_sai_desenvolvida_com_os_furos_das_duas_abas(obra):
    """152,35 + 70 − 4,75 = 217,6 mm, furos a 30 e a 217,6 − 30 = 187,6 mm de uma ponta; 145,25 na das costas."""
    p, e, _c, _r, _i = obra
    f = fb.fabricacao(e, p.criterios)
    tipos = {}
    for c in e.chapas_metalicas:
        x = cs.chapa_exata(e, c)
        tipos.setdefault(round(x.largura, 1), []).append(x)
    assert {k: len(v) for k, v in tipos.items()} == {217.6: 5, 145.2: 5} and all(len(set(v)) == 1 for v in tipos.values())
    for largura, (x, *_r) in tipos.items():
        us, vs_ = sorted({round(q[0], 1) for q in x.furos}), sorted({round(q[1], 1) for q in x.furos})
        assert len(x.furos) == 4 and us[1] - us[0] == pytest.approx(largura - 60.0, abs=0.11) and vs_[1] - vs_[0] == pytest.approx(80.0)
        assert x.peso == pytest.approx((x.largura * 140.0) * 4.75 * ACO * 1e-9, rel=0.05)
        assert x.linhas_de_dobra[0][0] == pytest.approx(x.linhas_de_dobra[0][2])
        assert min(abs(x.linhas_de_dobra[0][0] - k) for k in (67.6, largura - 67.6)) < 0.11                     # 70 − 4,75/2 da ponta da aba do apoio
    assert sum(n for c, n in f.avulsas.items()) == 10
    assert not any("CD" in a for a in f.avisos)


def test_a_chapa_dobrada_sai_no_arquivo_de_corte(obra):
    from estructo.aplicacoes import exportar_cnc
    p, e, _c, _r, _i = obra
    linhas = {x.descricao: x for x in exportar_cnc.linhas(e, p.criterios)}
    for descricao in ("217,6 × 140 × 4,75", "145,2 × 140 × 4,75"):
        assert linhas[descricao].quantidade == 5 and linhas[descricao].peca is not None
        assert linhas[descricao].avisos == [] and len(linhas[descricao].peca.dobras) == 1           # AS.7: a linha de dobra vai no arquivo


def test_a_dobra_em_outro_lugar_e_outra_chapa():
    """O mesmo retângulo de 170,25 × 140: abas de 100 e 75 mm, com os furos a 60 e 45 ou a 70 e 35 mm da dobra."""
    e = SimpleNamespace(parafusos_metalicos=[])

    def chapa(a, b, x):
        return cs.chapa_exata(e, _dobrada(contorno=[(0.0, 0.0), (a, 0.0), (a, 0.14), (0.0, 0.14)], aba=b, furos=[(x, 0.07, 14.0)]))
    # o furo a 60 mm da ponta do papel, na aba de 100 ou, virada, na de 75
    assert chapa(0.100, 0.075, 0.040) != chapa(0.075, 0.100, 0.015) and chapa(0.100, 0.075, 0.040).furos == chapa(0.075, 0.100, 0.015).furos


def test_a_prancha_tem_quatro_detalhes_e_as_chapas(obra):
    """Terça e barrote, cada um pelo lado aberto ou pelas costas: quatro tipos para as dez pontas."""
    p, e, _c, _r, _i = obra
    f = fb.fabricacao(e, p.criterios)
    do_vao = [n for n in mc.nos(mc.montar(e, f, fb.regras(e, p.criterios))) if n.soltas]
    assert len(do_vao) == 10 and {len(n.parafusos) for n in do_vao} <= {2, 4}
    docs = md.documentos(e, p.criterios)[0]
    textos = {d.nome: str(d) for d in docs}
    assert {"Chapa CH1", "Chapa CH2", "Quadro de nós"} <= set(textos) and sum(n.startswith("Detalhe ") for n in textos) == 6
    assert mn.LIGACAO_DO_VAO in textos["Quadro de nós"] and "Ch 217,6 × 140 × 4,75" in textos["Lista de material"]
    assert "SEÇÃO DA DOBRA" in textos["Chapa CH1"]


# --- tela -----------------------------------------------------------------------------------------------------------
def test_importar_ligacoes_na_tela(obra, qtbot, monkeypatch):
    from estructo.aco import verificacao_edificio as ve
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import em_segundo_plano
    p, _e, _t, _c = _com_vao(VAO)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(p)
    monkeypatch.setattr(em_segundo_plano, "executar", lambda fazer, *_a, **_k: fazer())
    monkeypatch.setattr(ve, "verificar", lambda projeto, e, _portico: _verificador(projeto, e).resultado())
    monkeypatch.setattr("estructo.execucao_global.portico_para_consulta", lambda *_a: None)
    avisos = []
    monkeypatch.setattr(j.ligacoes, "avisar", avisos.append)
    monkeypatch.setattr(j.ligacoes, "_importar_suportes", lambda _partes: False)          # os das terças têm teste próprio (MET.9m)
    assert j.ligacoes.importar() and avisos == ["10 cantoneiras dos vãos da cobertura no 3D."]
    e = j.projeto.edificios[0]
    assert len(e.chapas_metalicas) == 10
    assert not j.ligacoes.importar() and avisos[-1] == "As cantoneiras dos vãos da cobertura já estão no 3D."
    from estructo_ui.janelas import elementos as jel
    a = jel.AtributosChapaMetalica(e.chapas_metalicas[0], e)
    assert a.get("dobrada") == "70,0 mm" and min(x for x, _y in a.campos_de({"largura": 200.0})["contorno"]) == 0.0
    j.ligacoes.fechar()


def test_sem_portico_o_aviso_diz_e_o_resto_segue(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import em_segundo_plano
    p, _e, _t, _c = _com_vao(VAO)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(p)

    def falha(*_a, **_k):
        raise RuntimeError("pórtico instável")
    monkeypatch.setattr(em_segundo_plano, "executar", falha)
    avisos = []
    monkeypatch.setattr(j.ligacoes, "avisar", avisos.append)
    assert not j.ligacoes.importar() and avisos == ["Sem os suportes das terças e longarinas: pórtico instável. Sem as cantoneiras dos vãos da cobertura: pórtico instável."]


def test_a_ferramenta_acha_a_cantoneira_das_pecas_escolhidas():
    """As quatro peças do vão escolhidas juntas: em cada um dos quatro cantos, uma pode chegar à alma da outra, 8 pontas; com uma travessa e um barrote, só o canto delas."""
    from estructo.geometria import ligacoes_metalicas as gl
    _p, e, _t, c = _com_vao(VAO)
    b = _das(e, c)
    e.ligacoes_metalicas.clear()
    assert len(gl.candidatas(e, lgm.CANTONEIRA, [x.id for x in b.values()])) == 8
    assert len(gl.candidatas(e, lgm.CANTONEIRA, [b["T1"].id, b["B1"].id])) == 2
