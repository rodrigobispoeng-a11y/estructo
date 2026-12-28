"""BP.1: perfis e aços próprios. Oráculos: as propriedades publicadas dos perfis de fábrica (o próprio com as mesmas medidas tem de dar o
mesmo) e uma conta à mão."""
from __future__ import annotations

import json
import math
import multiprocessing
import pickle

import pytest

from estructo.aco import biblioteca as bb
from estructo.aco import materiais as mt
from estructo.aco import secoes as sc
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto, arquivo_provisorio
from estructo.modelo import barras_de_aco as ba
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.barras_metalicas import BarraMetalica

VS_410 = dict(tipo=bb.I_SOLDADO, h=410.0, b=180.0, tw=6.3, tf=12.5)


@pytest.fixture(autouse=True)
def _limpa():
    yield
    bb.assumir(None)
    bb.usar(bb.Biblioteca())


def _com(*perfis, acos=(), fora=()):
    b = bb.Biblioteca(perfis=[], acos=[], fora_de_uso=list(fora))
    for p in perfis:
        bb.guardar_perfil(b, p)
    for a in acos:
        bb.guardar_aco(b, a)
    bb.usar(b)
    return b


def _projeto(perfil: str, aco: str = "") -> Projeto:
    e = Edificio(nome="Galpão", pavimentos=[Pavimento(nome="Cobertura")])
    e.barras_metalicas = [BarraMetalica(nome="T1", perfil=perfil, inicio=(0.0, 0.0, 3.0), fim=(5.0, 0.0, 3.0))]
    p = Projeto(edificios=[e])
    if aco:
        p.criterios = [Criterio("metalicas_perfil_soldado", aco)]
    return p


def test_i_soldado_a_mao():
    """VS 410 × 180 × 6,3 × 12,5: A = 2·18·1,25 + 38,5·0,63 = 69,255 cm²; Ix = 18·41³/12 − 17,37·38,5³/12 = 20 776 cm⁴."""
    p = bb.perfil(bb.PerfilProprio("VE 410", **VS_410))
    s = sc.de_perfil(p)
    assert (p.familia, p.categoria) == (pf.SOLDADO["VS"], bb.CATEGORIA_PADRAO)
    assert s.area * 1e4 == pytest.approx(69.255, rel=1e-6)
    assert s.ix * 1e8 == pytest.approx(18 * 41 ** 3 / 12 - 17.37 * 38.5 ** 3 / 12, rel=1e-6)
    assert p.massa == pytest.approx(69.255 * 0.785, abs=0.006)
    assert s.soldado


@pytest.mark.parametrize(("h", "b", "serie"), [(300, 300, "CS"), (300, 200, "CVS"), (301, 200, "VS")])
def test_serie_do_soldado_pela_proporcao(h, b, serie):
    assert bb.perfil(bb.PerfilProprio("X", bb.I_SOLDADO, h=h, b=b, tw=8, tf=12.5)).familia == pf.SOLDADO[serie]


def test_copia_de_todo_perfil_de_fabrica_da_as_mesmas_propriedades():
    """Menos o U laminado, cujas propriedades publicadas o próprio não tem (teste seguinte), e o cabo de aço, que não se copia (MET.39c)."""
    for nome, p in pf.de_fabrica().items():
        if p.forma.startswith("2") or p.familia == pf.CABO:
            continue
        q = bb.perfil(bb.de_catalogo(p, "Cópia"))
        a, b = sc.de_perfil(p), sc.de_perfil(q)
        assert q.massa == pytest.approx(p.massa, rel=0.08), nome
        campos = ("area", "j") if p.familia == pf.U_LAMINADO else ("area", "ix", "iy", "wx", "wy", "zx", "zy", "j", "cw", "xg", "x0")
        for c in campos:
            assert getattr(b, c) == pytest.approx(getattr(a, c), rel=1e-6, abs=1e-12), (nome, c)


def test_u_laminado_proprio_contra_a_tabela_publicada():
    """D-3570: a seção com a mesa inclinada e os raios dá a área, ix, iy, wy e o centroide publicados: até 5 %, e a favor da segurança onde
    a diferença passa de 1,1 %."""
    for p in (p for p in pf.de_fabrica().values() if p.familia == pf.U_LAMINADO):
        s = sc.de_perfil(p)
        area, ix, iy, xg, yg = sc.do_contorno(pf.contorno(p))
        for calculado, publicado in ((area, s.area), (ix, s.ix), (iy, s.iy), (iy / (s.b / 2 - xg), s.wy)):
            assert -0.05 < calculado / publicado - 1 < 0.013, p.nome
        assert xg + s.b / 2 == pytest.approx(s.xg, rel=0.03)
        assert yg == pytest.approx(0, abs=1e-9)


@pytest.mark.parametrize(("d", "motivo"), [
    (bb.PerfilProprio("X", bb.I_SOLDADO, h=300, b=150, tw=6.3), "espessura da mesa"),
    (bb.PerfilProprio("X", bb.I_SOLDADO, h=20, b=150, tw=6.3, tf=12.5), "não cabem"),
    (bb.PerfilProprio("X", bb.I_LAMINADO, h=300, b=150, tw=6.3, tf=10, raio=90), "raio"),
    (bb.PerfilProprio("X", bb.I_LAMINADO, h=300, b=150, tw=6.3, tf=10, area=40), "área publicada"),
    (bb.PerfilProprio("X", bb.I_LAMINADO, h=310, b=165, tw=5.8, tf=6, raio=9.86, area=49.7), "área publicada"),
    (bb.PerfilProprio("X", bb.UE_DOBRADO, h=200, b=75, tw=2.65, enrijecedor=4), "enrijecedor"),
    (bb.PerfilProprio("X", bb.TUBO_CIRCULAR, h=100, tw=60), "tubo"),
    (bb.PerfilProprio("X", bb.TUBO_CIRCULAR, h=100, tw=5, massa=30), "massa"),
    (bb.PerfilProprio("X", bb.L_LAMINADO, b=math.nan, tw=5), "inválido"),
    (bb.PerfilProprio(" X", **VS_410), "nome"),
    (bb.PerfilProprio("X", "Trilho", h=100, b=100, tw=5), "tipo"),
])
def test_medidas_que_nao_fecham_sao_recusadas(d, motivo):
    with pytest.raises(ValueError, match=motivo):
        bb.perfil(d)


def test_o_proprio_entra_no_catalogo_nos_compostos_e_nas_buscas():
    _com(bb.PerfilProprio("VE 410", **VS_410), bb.PerfilProprio("Ue 220 especial", bb.UE_DOBRADO, h=220, b=75, tw=2.65, enrijecedor=25))
    assert list(pf.catalogo())[: len(pf.de_fabrica())] == list(pf.de_fabrica())
    assert sc.secao("VE 410").h == pytest.approx(0.41)
    assert "VE 410" in ba.da_familia(pf.SOLDADO["VS"])
    caixao = pf.perfil("2Ue 220 especial")
    assert pf.componente(caixao).nome == "Ue 220 especial"
    assert sc.secao(caixao.nome).b == pytest.approx(0.15)
    from estructo.aco import troca_perfis as tp
    assert "VE 410" in [p.nome for p in tp._candidatos("VS 400 × 28", None)]


def test_editar_nao_deixa_conta_velha_guardada():
    from estructo.aco import barra_carregada as bc
    _com(bb.PerfilProprio("VE 410", **VS_410))
    antes = sc.secao("VE 410").ix, bc.secao_da_barra("VE 410").ix
    _com(bb.PerfilProprio("VE 410", **VS_410 | {"tf": 16.0}))
    assert sc.secao("VE 410").ix > antes[0] and bc.secao_da_barra("VE 410").ix > antes[1]


def test_fora_de_uso_some_das_listas_mas_continua_valido():
    leve = "W 150 × 13,0"
    _com(fora=[leve, "U 50 × 20 × 2,00"])
    assert leve in pf.catalogo() and leve not in ba.da_familia(pf.W_HP) and leve in ba.da_familia(pf.W_HP, leve)
    assert "2U 50 × 20 × 2,00" not in ba.da_familia(pf.CAIXAO_U)
    from estructo.aco import barra_carregada as bc
    assert leve not in [p.nome for p in bc.perfis_da_familia(pf.W_HP)]
    todos = [p.nome for p in pf.de_fabrica().values() if p.familia == pf.W_HP]
    _com(fora=todos)                                         # a série inteira fora de uso não deixa a lista vazia
    assert list(ba.da_familia(pf.W_HP)) == todos


def test_aco_proprio_vale_no_criterio_na_chapa_e_na_conta():
    from estructo import criterios as cr
    from estructo.modelo import ligacoes_modelo as lgm
    d = cr.POR_CHAVE["metalicas_perfil_soldado"]
    assert not d.valido("USI SAC 350")
    _com(acos=[mt.Aco("USI SAC 350", 350, 500)])
    assert d.valido("USI SAC 350") and "USI SAC 350" in lgm.ACOS
    assert mt.aco("USI SAC 350").fu == 500
    assert d.opcoes[: len(mt.ACOS)] == tuple(a.nome for a in mt.ACOS)


@pytest.mark.parametrize(("fy", "fu", "avisos"), [(345, 450, 0), (450, 517.5, 0), (460, 600, 1), (300, 330, 1), (300, 320, 2)])
def test_limites_das_normas_no_aco(fy, fu, avisos):
    assert bb.avisos_do_aco(mt.Aco("X", fy, fu)).count("Fora") == avisos


def test_aco_impossivel_e_nome_repetido():
    b = bb.Biblioteca()
    for a in (mt.Aco("X", 350, 300), mt.Aco("X", 50, 300), mt.Aco("", 350, 500), mt.Aco("astm a36", 250, 400)):
        with pytest.raises(ValueError):
            bb.guardar_aco(b, a)
    with pytest.raises(ValueError, match="já existe"):
        bb.guardar_perfil(b, bb.PerfilProprio("w 310×38,7", **VS_410))


def test_arquivo_vai_e_volta(tmp_path):
    b = _com(bb.PerfilProprio("VE 410", categoria="Vigas da ponte", **VS_410), acos=[mt.Aco("SAC 350", 350, 500)], fora=["W 150 × 13,0"])
    bb.gravar(b, tmp_path / bb.NOME_ARQUIVO)
    lida = bb.abrir(tmp_path / bb.NOME_ARQUIVO)
    assert lida == b and lida.categorias == [bb.CATEGORIA_PADRAO, "Vigas da ponte"]
    assert bb.abrir(tmp_path / "nenhum.json") == bb.Biblioteca()
    dados = bb.para_dados(b)
    dados["perfis"][0]["tf"] = 300
    (tmp_path / "ruim.json").write_text(json.dumps(dados), encoding="utf-8")
    with pytest.raises(bb.ArquivoInvalido, match="VE 410"):
        bb.abrir(tmp_path / "ruim.json")


def test_categorias_e_importar():
    b = _com(bb.PerfilProprio("VE 410", **VS_410))
    bb.renomear_categoria(b, bb.CATEGORIA_PADRAO, "Vigas")
    assert (b.categorias, b.perfis[0].categoria) == (["Vigas"], "Vigas")
    outra = bb.Biblioteca(perfis=[bb.PerfilProprio("VE 410", **VS_410 | {"tf": 16.0}), bb.PerfilProprio("VE 500", **VS_410 | {"h": 500.0})])
    assert bb.juntar(b, outra) == (["VE 500"], ["VE 410"])
    assert b.perfis[0].tf == 12.5
    assert bb.nome_livre(b, "VE 410") == "VE 410 2"


def test_projeto_leva_os_proprios_que_usa_e_abre_sem_a_biblioteca(tmp_path):
    _com(bb.PerfilProprio("VE 410", **VS_410), bb.PerfilProprio("VE 500", **VS_410 | {"h": 500.0}), acos=[mt.Aco("SAC 350", 350, 500)])
    caminho = tmp_path / "obra.json"
    arquivo_provisorio.salvar(_projeto("VE 410", "SAC 350"), caminho)
    bb.usar(bb.Biblioteca())
    assert "VE 410" not in pf.catalogo()
    lido = arquivo_provisorio.abrir(caminho)
    assert [d["nome"] for d in lido.perfis_proprios] == ["VE 410"] and [d["nome"] for d in lido.acos_proprios] == ["SAC 350"]
    assert sc.secao("VE 410").h == pytest.approx(0.41) and mt.aco("SAC 350").fy == 350
    assert not [p for p in lido.edificios[0].barras_metalicas if p.perfil not in pf.catalogo()]
    bb.assumir(None)
    assert "VE 410" not in pf.catalogo()


def test_o_composto_leva_o_perfil_de_que_e_feito():
    _com(bb.PerfilProprio("L 45 especial", bb.L_LAMINADO, b=45, tw=4.75))
    p = _projeto("2L 45 especial (8 mm)")
    assert bb.usados(p) == {"L 45 especial"}


def test_no_projeto_aberto_vale_a_medida_dele():
    _com(bb.PerfilProprio("VE 410", **VS_410))
    p = _projeto("VE 410")
    bb.sincronizar(p)
    bb.assumir(p)
    assert bb.so_do_projeto() == ({}, {})
    _com(bb.PerfilProprio("VE 410", **VS_410 | {"tf": 16.0}))
    assert sc.secao("VE 410").tf == pytest.approx(0.0125) and list(bb.so_do_projeto()[0]) == ["VE 410"]
    outro = _projeto("VE 410")                               # um arquivo lido para comparar não muda o projeto aberto
    outro.perfis_proprios = [bb.asdict(bb.PerfilProprio("VE 410", **VS_410 | {"tf": 19.0}))]
    bb.completar(outro)
    assert sc.secao("VE 410").tf == pytest.approx(0.0125)


def test_definicao_entra_na_chave_do_resultado_guardado():
    from estructo.execucao_global import chave_do_portico
    from estructo.memoria_global import conteudo_do_modelo
    chaves = []
    p = _projeto("VE 410")
    for tf in (12.5, 16.0):
        _com(bb.PerfilProprio("VE 410", **VS_410 | {"tf": tf}))
        chaves.append((chave_do_portico(p, p.edificios[0]), conteudo_do_modelo(p, p.edificios[0])))
    assert None not in chaves[0] and chaves[0][0] != chaves[1][0] and chaves[0][1] != chaves[1][1]


def _no_processo(nome: str, aco: str):
    return sc.secao(nome).area, mt.aco(aco).fy


def test_processo_de_trabalho_do_windows_conhece_os_proprios():
    """O processo começa do zero (spawn) e só recebe nomes."""
    _com(bb.PerfilProprio("VE 410", **VS_410), acos=[mt.Aco("SAC 350", 350, 500)])
    with multiprocessing.get_context("spawn").Pool(1) as pool:
        area, fy = pool.apply(_no_processo, ("VE 410", "SAC 350"))
    assert area == sc.secao("VE 410").area and fy == 350


def test_projeto_que_viaja_leva_as_definicoes():
    _com(bb.PerfilProprio("VE 410", **VS_410))
    dados = pickle.dumps(_projeto("VE 410"))
    bb.usar(bb.Biblioteca())
    pickle.loads(dados)
    assert "VE 410" in pf.catalogo()


def test_verificacao_do_edificio_com_o_proprio_e_a_do_perfil_igual_de_fabrica():
    """O segundo caminho: a cópia de um perfil de fábrica tem de sair com o mesmo aproveitamento, e o aço próprio com a resistência dele."""
    from estructo.aco import lista_de_perfis as lp
    from tests.test_troca_perfis_met21b import _com_travessa
    p, e, t = _com_travessa()
    _com(bb.de_catalogo(pf.perfil(t.perfil), "Cópia da travessa"), acos=[mt.Aco("Igual ao Gr. 50", 345, 450)])
    p.criterios = [*p.criterios, Criterio("metalicas_perfil_w", "Igual ao Gr. 50")]
    grupo, = lp.grupos_da_peca(e, t.id)
    lista = {x.perfil: x for x in lp.listar(lp.verificador(p, e), grupo)}
    a, b = lista["Cópia da travessa"], lista[t.perfil]
    assert (a.resistencia, a.flecha, a.esbeltez) == pytest.approx((b.resistencia, b.flecha, b.esbeltez), rel=1e-6)


def test_dobrado_proprio_nas_faixas_finitas():
    from estructo.aco import barra_carregada as bc
    _com(bb.de_catalogo(pf.perfil("Ue 200 × 75 × 25 × 2,65"), "Terça"))
    r = [bc.calcular(bc.DadosBarra(perfil=n, vao=5.0)) for n in ("Terça", "Ue 200 × 75 × 25 × 2,65")]
    assert r[0].critica.nome == r[1].critica.nome and r[0].critica.aproveitamento == pytest.approx(r[1].critica.aproveitamento, rel=2e-3)


def test_nome_que_e_o_do_caixao_de_outro_e_recusado():
    b = bb.Biblioteca()
    bb.guardar_perfil(b, bb.PerfilProprio("50x25x2", bb.U_DOBRADO, h=50, b=25, tw=2))
    with pytest.raises(ValueError, match="já existe"):
        bb.guardar_perfil(b, bb.PerfilProprio("250x25x2", bb.U_DOBRADO, h=250, b=25, tw=2))
    b = bb.Biblioteca()
    bb.guardar_perfil(b, bb.PerfilProprio("250x25x2", bb.U_DOBRADO, h=250, b=25, tw=2))
    with pytest.raises(ValueError, match="já existe"):
        bb.guardar_perfil(b, bb.PerfilProprio("50x25x2", bb.U_DOBRADO, h=50, b=25, tw=2))


def _com_projeto(_projeto):
    return "VE 500" in pf.catalogo(), sc.secao("VE 410").tf, pf.fora_de_uso(pf.perfil("W 150 × 13,0"))


def test_processo_que_recebe_o_projeto_tem_a_biblioteca_inteira():
    _com(bb.PerfilProprio("VE 410", **VS_410), bb.PerfilProprio("VE 500", **VS_410 | {"h": 500.0}), fora=["W 150 × 13,0"])
    with multiprocessing.get_context("spawn").Pool(1) as pool:
        assert pool.apply(_com_projeto, (_projeto("VE 410"),)) == (True, pytest.approx(0.0125), True)


def test_dois_projetos_lidos_sem_tela(tmp_path):
    """Vale o último lido; copiar o projeto não troca a medida que ele traz."""
    import copy
    for nome, tf in (("a", 12.5), ("b", 19.0)):
        _com(bb.PerfilProprio("VE 410", **VS_410 | {"tf": tf}))
        arquivo_provisorio.salvar(_projeto("VE 410"), tmp_path / f"{nome}.json")
    bb.usar(bb.Biblioteca())
    a = arquivo_provisorio.abrir(tmp_path / "a.json")
    b = arquivo_provisorio.abrir(tmp_path / "b.json")
    assert sc.secao("VE 410").tf == pytest.approx(0.019)
    bb.assumir(a)
    assert sc.secao("VE 410").tf == pytest.approx(0.0125)
    assert copy.deepcopy(b).perfis_proprios[0]["tf"] == 19.0 and sc.secao("VE 410").tf == pytest.approx(0.0125)
