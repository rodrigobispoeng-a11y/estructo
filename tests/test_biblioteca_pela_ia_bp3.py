"""BP.3: a IA lista, cria, copia, edita, apaga e tira de uso na biblioteca do escritório; só o aceite do engenheiro grava. Oráculo da ida e volta: o
item de fábrica copiado sai dos dados igual ao que entrou."""
from __future__ import annotations

import pytest

from estructo.aco import biblioteca as bb
from estructo.aco import biblioteca_dados as bd
from estructo.aco import materiais as mt
from estructo.aco import meios_proprios as mp
from estructo.mcp import sessao as ss
from estructo.mcp.servidor import criar_servidor
from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import produtos_fechamento as pr
from estructo.modelo.comandos import ComandoRecusado
from tests.test_mcp_m2a import _rodar

ACO = {"nome": "Aço fictício 380", "fy": 380, "fu": 490}


@pytest.fixture(autouse=True)
def _limpa():
    yield
    bb.assumir(None)
    bb.usar(bb.Biblioteca())


def _sessao(tmp_path, nivel=ss.NIVEL_PROPOSTA, com_arquivo=True):
    e = Edificio("Torre", pavimentos=[Pavimento("Térreo", 0.0), Pavimento("Cobertura", 5.0)])
    p = Projeto(obra=Obra("O", autores=["A"]), edificios=[e])
    arquivo = tmp_path / bb.NOME_ARQUIVO
    return ss.Sessao(p, nivel=nivel, cliente="Claude", biblioteca=(lambda fazer: bb.mudar(arquivo, fazer)) if com_arquivo else None), arquivo


def _aceitar(s, ferramenta, **params):
    r = s.chamar(ferramenta, params)
    assert r["resultado"] == ss.PROPOSTA, r
    s.aceitar(r["proposta"])
    return r


# --- dados --------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("nome", list(pr.PRODUTOS))
def test_produto_vai_e_volta(nome):
    x = bd._copia(bd.PRODUTOS, nome, "Cópia")  # noqa: SLF001
    assert bd.de_json(bd.PRODUTOS, bd.para_json(x)) == x


def test_perfis_acos_e_meios_vao_e_voltam():
    vistos = set()
    for p in pf.catalogo().values():
        if p.familia in vistos or p.familia == pf.CABO or not bb.pode_tirar_de_uso(p):          # o cabo de aço não se copia (MET.39c)
            continue
        vistos.add(p.familia)
        x = bd._copia(bd.PERFIS, p.nome, "Cópia")  # noqa: SLF001
        assert bd.de_json(bd.PERFIS, bd.para_json(x)) == x, p.nome
    assert len(vistos) >= 9
    for grupo, nomes in ((bd.ACOS, [a.nome for a in mt.ACOS]), (bd.MEIOS, [x for x in mp.que_valem() if x[0]])):
        for n in nomes:
            tipo, nome = n if grupo == bd.MEIOS else ("", n)
            x = bd._copia(grupo, nome, "Cópia", tipo)  # noqa: SLF001
            assert bd.de_json(grupo, bd.para_json(x)) == x, n


def test_unidades_do_produto():
    d = bd.ler(bd.PRODUTOS, "MF-75")["dados"]
    assert (d["util"], d["altura"], d["comprimento"]) == (820.0, 75.0, 12.0)
    assert d["espessuras"][0]["e"] == 0.8 and d["espessuras"][0]["laje"]["area"] == 1112


@pytest.mark.parametrize("grupo, dados, motivo", [
    (bd.ACOS, {"nome": "X", "fy": 300}, "falta fu"), (bd.ACOS, ACO | {"cor": 1}, "campo desconhecido: cor"), ("outros", ACO, "grupo desconhecido"),
    (bd.PRODUTOS, {"nome": "X", "linha": pr.TELHA, "util": 980, "comprimento": 12, "espessuras": [{"e": "0,5"}]}, "e não é número"),
])
def test_dados_que_nao_servem(grupo, dados, motivo):
    with pytest.raises(ValueError, match=motivo):
        bd.criar(grupo, dados)


# --- sessão -------------------------------------------------------------------------------------------------------------
def test_listar_e_ler_pelo_servidor(tmp_path):
    s, _arquivo = _sessao(tmp_path, ss.NIVEL_LEITURA)
    (resumo, _), (categorias, _), (w, _), (item, _), (erro, falhou) = _rodar(
        criar_servidor(s), ("listar_biblioteca", {}), ("listar_biblioteca", {"grupo": "perfis"}), ("listar_biblioteca", {"grupo": "perfis", "busca": "w200 × 15"}),
        ("ler_item_da_biblioteca", {"grupo": "perfis", "nome": "W 200 × 15,0"}), ("listar_biblioteca", {"grupo": "tijolos"}))
    assert resumo["grupos"]["aços"] == len(mt.ACOS)
    assert "itens" not in categorias and sum(categorias["categorias"].values()) == len(pf.catalogo())
    assert [i["nome"] for i in w["itens"]] == ["W 200 × 15,0"]
    assert item["origem"] == bd.FABRICA and item["dados"]["h"] == 200 and item["propriedades"]["A (cm²)"] == pytest.approx(19.4, abs=0.1)
    assert falhou and "grupo desconhecido" in erro


@pytest.mark.parametrize("nivel", [ss.NIVEL_PROPOSTA, ss.NIVEL_EXECUCAO])
def test_so_o_aceite_grava(tmp_path, nivel):
    s, arquivo = _sessao(tmp_path, nivel)
    (r, erro), = _rodar(criar_servidor(s), ("criar_na_biblioteca", {"grupo": "aços", "dados": ACO}))
    assert not erro and r["resultado"] == ss.PROPOSTA and ACO["nome"] in r["descricao"]
    assert not arquivo.exists() and ACO["nome"] not in [a.nome for a in mt.acos()] and s.previa(r["proposta"]) is None
    s.projeto.revisao += 1                                    # o projeto mudou, e a biblioteca não depende dele
    s.aceitar(r["proposta"])
    assert bb.abrir(arquivo).acos == [mt.Aco(**ACO)] == bb.do_escritorio().acos and s.listar_propostas() == []
    assert [x["resultado"] for x in s.projeto.registro_ia] == [ss.PROPOSTA, ss.ACEITA]
    r = s.chamar("apagar_da_biblioteca", {"grupo": "aços", "nomes": [ACO["nome"]]})
    s.recusar(r["proposta"])
    assert bb.abrir(arquivo).acos and s.projeto.registro_ia[-1]["resultado"] == ss.RECUSADA_USUARIO


def test_copiar_editar_apagar_e_tirar_de_uso(tmp_path):
    s, _arquivo = _sessao(tmp_path)
    nome, = _aceitar(s, "copiar_na_biblioteca", grupo="perfis", nome="W 200 × 15,0", mudancas={"categoria": "Fornecedor X"})["biblioteca"]
    assert pf.perfil(nome).area == pf.perfil("W 200 × 15,0").area and "Fornecedor X" in bb.do_escritorio().categorias
    _aceitar(s, "copiar_na_biblioteca", grupo="telhas e painéis", nome="Trapezoidal 40/980", novo_nome="Telha X")
    telha = bd.ler(bd.PRODUTOS, "Telha X")["dados"]
    _aceitar(s, "editar_na_biblioteca", grupo="telhas e painéis", nome="Telha X", mudancas={"espessuras": telha["espessuras"][:1], "nome": "Telha Y"})
    assert "Telha X" not in pr.produtos() and len(pr.produtos()["Telha Y"].variantes) == 1
    _aceitar(s, "apagar_da_biblioteca", grupo="telhas e painéis", nomes=["Telha Y"])
    assert "Telha Y" not in pr.produtos()
    _aceitar(s, "usar_perfis_da_biblioteca", nomes=["W 200 × 15,0"])
    assert pf.fora_de_uso(pf.perfil("W 200 × 15,0"))
    _aceitar(s, "usar_perfis_da_biblioteca", nomes=["W 200 × 15,0"], em_uso=True)
    assert not pf.fora_de_uso(pf.perfil("W 200 × 15,0"))


@pytest.mark.parametrize("nome, params, motivo", [
    ("editar_na_biblioteca", {"grupo": "aços", "nome": "ASTM A36", "mudancas": {"fy": 260}}, "copie para editar"),
    ("editar_na_biblioteca", {"grupo": "aços", "nome": "Nenhum", "mudancas": {"fy": 260}}, "não existe"),
    ("criar_na_biblioteca", {"grupo": "aços", "dados": ACO | {"nome": "ASTM A36"}}, "já existe"),
    ("criar_na_biblioteca", {"grupo": "aços", "dados": ACO | {"fu": 300}}, "fu tem de ser maior"),
    ("apagar_da_biblioteca", {"grupo": "aços", "nomes": ["ASTM A36"]}, "de fábrica não se apaga"),
    ("usar_perfis_da_biblioteca", {"nomes": ["2U 50 × 20 × 3,35"]}, "só se tira de uso"),
])
def test_recusas(tmp_path, nome, params, motivo):
    s, arquivo = _sessao(tmp_path)
    r = s.chamar(nome, params)
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and motivo in r["motivo"] and not s.propostas and not arquivo.exists()


def test_em_uso_no_projeto_nao_muda_de_valor(tmp_path):
    s, _arquivo = _sessao(tmp_path)
    _aceitar(s, "copiar_na_biblioteca", grupo="perfis", nome="W 200 × 15,0", novo_nome="W do escritório")
    s.projeto.edificios[0].barras_metalicas.append(bm.BarraMetalica("B1", inicio=(0.0, 0.0, 0.0), fim=(0.0, 0.0, 5.0), perfil="W do escritório"))
    bb.assumir(s.projeto)
    r = s.chamar("editar_na_biblioteca", {"grupo": "perfis", "nome": "W do escritório", "mudancas": {"massa": 15.5}})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "em uso no projeto" in r["motivo"]
    r = _aceitar(s, "apagar_da_biblioteca", grupo="perfis", nomes=["W do escritório"])
    assert "em uso no projeto aberto" in r["descricao"] and pf.perfil("W do escritório").h == 200


def test_o_engenheiro_ve_os_valores_e_os_avisos(tmp_path):
    s, _arquivo = _sessao(tmp_path)
    r = _aceitar(s, "criar_na_biblioteca", grupo="aços", dados=ACO | {"fy": 900, "fu": 901})
    assert "fy: 900" in r["detalhe"] and "Fora da NBR 8800" in r["detalhe"]
    r = s.chamar("editar_na_biblioteca", {"grupo": "aços", "nome": ACO["nome"], "mudancas": {"fy": 350, "fu": 485}})
    assert "fy: 900 → 350" in r["detalhe"] and "Atenção" not in r["detalhe"] and "nome" not in r["detalhe"]


def test_medida_nova_recalcula_area_e_massa():
    """W 200 × 15,0 com a alma de 4,3 para 5 mm: a massa e a área publicadas (19,4 cm²) não valem mais. À mão, 2·10·0,52 + (20 − 1,04)·0,5 = 19,88 cm² e o
    raio, que fica."""
    item = bd._com(bd.PERFIS, bd._copia(bd.PERFIS, "W 200 × 15,0", "X"), {"tw": 5.0})  # noqa: SLF001
    assert (item.area, item.massa) == (0.0, 0.0)
    assert bb.perfil(item).area == pytest.approx(19.88 + 0.8584 * (item.raio / 10) ** 2, abs=0.01)
    item = bd._com(bd.PERFIS, bd._copia(bd.PERFIS, "W 200 × 15,0", "X"), {"categoria": "Y"})  # noqa: SLF001
    assert (item.area, item.massa) == (19.4, 15.0)


def test_nome_repetido_entre_os_tipos_e_numero_enorme(tmp_path):
    s, _arquivo = _sessao(tmp_path)
    r = s.chamar("copiar_na_biblioteca", {"grupo": bd.MEIOS, "nome": "5.8"})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and mp.HASTE_QUIMICA in r["motivo"]
    _aceitar(s, "copiar_na_biblioteca", grupo=bd.MEIOS, nome="5.8", novo_nome="Haste X", tipo=mp.HASTE_QUIMICA)
    assert bb.do_escritorio().meios[0].tipo == mp.HASTE_QUIMICA
    assert s.chamar("criar_na_biblioteca", {"grupo": bd.ACOS, "dados": ACO | {"fy": 10 ** 400}})["resultado"] == ss.RECUSADA_VALIDACAO


def test_a_biblioteca_mudou_antes_do_aceite(tmp_path):
    s, arquivo = _sessao(tmp_path)
    r = s.chamar("criar_na_biblioteca", {"grupo": "aços", "dados": ACO})
    bb.mudar(arquivo, lambda b: bb.guardar_aco(b, mt.Aco(ACO["nome"], 350, 500)))
    with pytest.raises(ComandoRecusado, match="já existe"):
        s.aceitar(r["proposta"])
    assert bb.abrir(arquivo).acos == [mt.Aco(ACO["nome"], 350, 500)] and s.projeto.registro_ia[-1]["resultado"] == ss.RECUSADA_VALIDACAO


def test_leitura_e_sem_tela_nao_mudam(tmp_path):
    for s, motivo in ((_sessao(tmp_path, ss.NIVEL_LEITURA)[0], "nível Leitura"), (_sessao(tmp_path, ss.NIVEL_EXECUCAO, False)[0], "Estructo aberto")):
        with pytest.raises(ss.PermissaoNegada, match=motivo):
            s.chamar("criar_na_biblioteca", {"grupo": "aços", "dados": ACO})
        assert s.projeto.registro_ia[-1]["resultado"] == ss.NEGADA_NIVEL
    assert "não foi lida" in s.chamar("listar_biblioteca")["aviso"]


def test_aceite_no_painel_do_estructo(qtbot, tmp_path):
    from estructo_ui.principal import perfis_e_materiais as pm
    from tests.test_cortes_edicao import _janela
    janela, *_ = _janela(qtbot)
    janela.preferencias.pasta_bibliotecas = str(tmp_path)
    r = janela.sessao_ia._sessao_do_projeto().chamar("criar_na_biblioteca", {"grupo": "aços", "dados": ACO})  # noqa: SLF001
    janela.abrir_propostas_ia()
    painel = janela.painel_ia
    painel.atualizar()
    assert painel.lista.item(0).text() == f"{r['proposta']} · Biblioteca do escritório: criar aço {ACO['nome']}"
    assert "todos os projetos" in painel.lista.item(0).toolTip()
    assert "fy: 380" in painel.detalhe.text() and "MPa" in painel.detalhe.text() and not painel.detalhe.isHidden()
    painel.aceitar.click()
    assert painel.detalhe.isHidden()
    assert "gravada na biblioteca" in painel.mensagem.text() and painel.lista.count() == 0
    assert [a.nome for a in bb.abrir(pm.caminho_da_biblioteca(janela.preferencias)).acos] == [ACO["nome"]]
