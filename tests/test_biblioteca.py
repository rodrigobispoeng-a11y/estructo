"""C.8: bibliotecas do escritório (salvar, abrir, comparar antes de aplicar, aplicar)."""
import json

import pytest

from estructo.modelo import Criterio, Edificio, Material, Obra, Projeto, Secao
from estructo.modelo import biblioteca as bib
from estructo.modelo.arquivo_provisorio import ArquivoInvalido


def _projeto():
    e = Edificio("Torre")
    return Projeto(obra=Obra("X"), edificios=[e],
                   materiais=[Material("C30", "concreto", 30.0), Material("CA-50", "aço passivo", 500.0)],
                   secoes=[Secao("V", "retangular", {"b": 0.2, "h": 0.6})],
                   criterios=[Criterio("gama_c", 1.5, "escritório"), Criterio("gama_s", 1.2, "edifício", e.id)])


def test_biblioteca_do_projeto_leva_so_criterios_do_escritorio(tmp_path):
    b = bib.do_projeto(_projeto(), "Escritório")
    assert [c.chave for c in b.criterios] == ["gama_c"]
    caminho = bib.salvar(b, tmp_path / ("e" + bib.EXTENSAO))
    assert bib.abrir(caminho) == b


def test_abrir_e_estrito(tmp_path):
    caminho = tmp_path / "x.json"
    caminho.write_text(json.dumps({"formato": bib.FORMATO, "versao_formato": 1,
                                   "biblioteca": {"nome": "a", "extra": 1}}), encoding="utf-8")
    with pytest.raises(ArquivoInvalido, match="desconhecidos"):
        bib.abrir(caminho)
    caminho.write_text(json.dumps({"formato": bib.FORMATO, "versao_formato": 1, "biblioteca": {
        "criterios": [{"chave": "gama_c", "valor": 1.5, "escopo": "edifício", "alvo": "x"}]}}), encoding="utf-8")
    with pytest.raises(ArquivoInvalido, match="escritório"):
        bib.abrir(caminho)
    caminho.write_text("{}", encoding="utf-8")
    with pytest.raises(ArquivoInvalido, match="não é uma biblioteca"):
        bib.abrir(caminho)


def _biblioteca():
    return bib.Biblioteca("Padrão", [
        Material("C30", "concreto", 30.0),                      # igual
        Material("CA-50", "aço passivo", 500.0, 200000.0),      # substitui (E)
        Material("C40", "concreto", 40.0),                      # novo
    ], [Criterio("gama_c", 1.4, "escritório"), Criterio("flecha_denominador", 300.0, "escritório")])


def test_comparar_antes_de_aplicar():
    projeto = _projeto()
    d = {(x.tipo, x.nome): x for x in bib.comparar(projeto, _biblioteca())}
    assert d[("material", "C30")].acao == "igual"
    aco = d[("material", "CA-50")]
    assert aco.acao == "substitui" and aco.antes is projeto.materiais[1] and aco.depois.modulo == 200000.0
    assert d[("material", "C40")].acao == "novo" and d[("material", "C40")].antes is None
    gama_c = d[("critério", "γc (concreto, combinações normais)")]
    assert (gama_c.acao, gama_c.antes, gama_c.depois) == ("substitui", 1.5, 1.4)
    flecha = d[("critério", "Flecha limite em lajes: vão / n (aceitabilidade visual)")]
    assert (flecha.acao, flecha.antes, flecha.chave) == ("novo", None, "flecha_denominador")


def test_aplicar_mantem_ids_e_o_que_a_biblioteca_nao_traz():
    projeto = _projeto()
    id_aco = projeto.materiais[1].id
    materiais, criterios = bib.aplicar(projeto, _biblioteca())
    assert [m.nome for m in materiais] == ["C30", "CA-50", "C40"]
    assert materiais[1].id == id_aco and materiais[1].modulo == 200000.0
    assert sorted((c.chave, c.escopo, c.valor) for c in criterios) == [
        ("flecha_denominador", "escritório", 300.0), ("gama_c", "escritório", 1.4), ("gama_s", "edifício", 1.2)]
    assert projeto.materiais[1].modulo is None   # projeto intacto até o comando de desfazer aplicar


# --- ids ao aplicar (revisão C.8) ---

def _ids_repetidos(projeto):
    from estructo.modelo import ERRO, validar
    return [p for p in validar(projeto) if p.severidade == ERRO and p.caminho == "id"]


def test_aplicar_biblioteca_do_proprio_projeto_com_material_renomeado_nao_repete_id():
    projeto = _projeto()
    b = bib.do_projeto(projeto, "Escritório")
    projeto.materiais[0].nome = "C30-A"          # o C30 da biblioteca passa a ser "novo"
    projeto.materiais, projeto.criterios = bib.aplicar(projeto, b)
    assert [m.nome for m in projeto.materiais] == ["C30-A", "CA-50", "C30"]
    assert projeto.materiais[2].id != projeto.materiais[0].id
    assert _ids_repetidos(projeto) == []


def test_aplicar_criterio_cujo_id_virou_escopo_edificio_no_projeto_nao_repete_id():
    projeto = _projeto()
    b = bib.do_projeto(projeto, "Escritório")    # leva gama_c (escritório) com o id do projeto
    gama_c = projeto.criterios[0]
    gama_c.escopo, gama_c.alvo = "edifício", projeto.edificios[0].id
    projeto.criterios = [gama_c]                # gama_s de edifício sairia repetido no mesmo alvo
    projeto.materiais, projeto.criterios = bib.aplicar(projeto, b)
    assert sorted((c.chave, c.escopo) for c in projeto.criterios) == [("gama_c", "edifício"), ("gama_c", "escritório")]
    assert len({c.id for c in projeto.criterios}) == 2
    assert _ids_repetidos(projeto) == []


# --- leitura estrita (revisão C.8) ---

def _arquivo(tmp_path, biblioteca):
    caminho = tmp_path / ("b" + bib.EXTENSAO)
    caminho.write_text(json.dumps({"formato": bib.FORMATO, "versao_formato": 1, "biblioteca": biblioteca}),
                       encoding="utf-8")
    return caminho


def test_abrir_fora_de_utf8(tmp_path):
    caminho = tmp_path / "x.json"
    caminho.write_bytes(('{"formato": "%s", "nome": "ç"}' % bib.FORMATO).encode("latin-1"))
    with pytest.raises(ArquivoInvalido, match="UTF-8"):
        bib.abrir(caminho)


@pytest.mark.parametrize("valor", [[], "texto", 1])
def test_abrir_biblioteca_com_tipo_errado(tmp_path, valor):
    with pytest.raises(ArquivoInvalido, match="biblioteca: esperado objeto"):
        bib.abrir(_arquivo(tmp_path, valor))


@pytest.mark.parametrize("campo,valor,mensagem", [
    ("resistencia", "30", "resistencia: esperado número"),
    ("resistencia", True, "resistencia: esperado número"),
    ("peso_especifico", None, "peso_especifico: esperado número"),
    ("modulo", "alto", "modulo: esperado número ou null"),
    ("nome", 30, "nome: esperado texto"),
    ("tipo", ["concreto"], "tipo: esperado texto"),
    ("origens", ["usuário"], "origens: esperado objeto"),
])
def test_abrir_material_com_tipo_errado(tmp_path, campo, valor, mensagem):
    material = {"nome": "C30", "tipo": "concreto", "resistencia": 30.0, campo: valor}
    with pytest.raises(ArquivoInvalido, match=mensagem):
        bib.abrir(_arquivo(tmp_path, {"materiais": [material]}))


def test_abrir_listas_com_tipo_errado(tmp_path):
    with pytest.raises(ArquivoInvalido, match="materiais: esperado lista"):
        bib.abrir(_arquivo(tmp_path, {"materiais": "C30"}))
    with pytest.raises(ArquivoInvalido, match="criterios: esperado lista"):
        bib.abrir(_arquivo(tmp_path, {"criterios": {"chave": "gama_c"}}))


@pytest.mark.parametrize("criterio,mensagem", [
    ({"chave": "gama_x", "valor": 1.4}, "critério desconhecido"),
    ({"chave": "gama_c", "valor": "1,4"}, "valor: esperado número"),
    ({"chave": "gama_c", "valor": True}, "valor: esperado número"),
    ({"chave": "gama_c", "valor": 3.0}, "fora da faixa"),       # faixa do catálogo 1,0 a 2,0
    ({"chave": "gama_c", "valor": 1.4, "alvo": 5}, "alvo: esperado texto"),
])
def test_abrir_criterio_invalido(tmp_path, criterio, mensagem):
    with pytest.raises(ArquivoInvalido, match=mensagem):
        bib.abrir(_arquivo(tmp_path, {"criterios": [criterio]}))


def test_abrir_criterio_repetido(tmp_path):
    criterios = [{"chave": "gama_c", "valor": 1.4}, {"chave": "gama_c", "valor": 1.5}]
    with pytest.raises(ArquivoInvalido, match="critério repetido"):
        bib.abrir(_arquivo(tmp_path, {"criterios": criterios}))


# --- o que fica invalidado ao aplicar (revisão C.8) ---

def test_afetados_ignora_criterio_igual():
    from estructo.criterios import POR_CHAVE
    projeto = _projeto()                        # gama_c = 1,5 no escritório
    b = bib.Biblioteca("x", [Material("C30", "concreto", 30.0)],               # material igual
                       [Criterio("gama_c", 1.5, "escritório"),                    # igual: não conta
                        Criterio("flecha_denominador", 300.0, "escritório")])     # novo: conta
    assert bib.afetados_por_aplicacao(projeto, b) == list(POR_CHAVE["flecha_denominador"].afeta)
    b.criterios.pop()
    assert bib.afetados_por_aplicacao(projeto, b) == []


@pytest.mark.parametrize("material", [Material("C40", "concreto", 40.0),                # novo
                                      Material("C30", "concreto", 30.0, 30000.0)])      # substitui
def test_afetados_inclui_material_novo_ou_substituido(material):
    projeto = _projeto()
    efeitos = bib.afetados_por_aplicacao(projeto, bib.Biblioteca("x", [material], []))
    assert "análise global (esforços)" in efeitos
    assert {"dimensionamento de vigas", "dimensionamento de pilares", "dimensionamento de lajes"} <= set(efeitos)
    assert efeitos == list(bib.RESULTADOS_MATERIAL)
