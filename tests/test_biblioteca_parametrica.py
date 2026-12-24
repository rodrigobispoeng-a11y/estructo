"""N.4b: biblioteca de objetos paramétricos (arquivo, edição, importação e os exemplos de fábrica).

Oráculos à mão dos exemplos com os valores padrão (volumes em m³):
- Mesa (L 1,2; B 0,8; H 0,75; e 0,04; p 0,05): 1,2·0,8·0,04 + 4·0,05²·0,71 = 0,0384 + 0,0071 = 0,0455.
- Reservatório cilíndrico (D 2; H 2,5; ht 0,5): corpo π·1²·2,5 = 2,5π; tampa cônica π·1²·0,5/3 = π/6;
  soma 2,5π + π/6 = 8π/3 ≈ 8,37758.
- Pilar metálico I (comp 3; b 0,2; h 0,3; tf 0,012; tw 0,008; ep 0,025): placa 0,3·0,4·0,025 = 0,003; perfil
  (2·0,2·0,012 + (0,3 − 0,024)·0,008)·(3 − 0,025) = (0,0048 + 0,002208)·2,975 = 0,007008·2,975 = 0,0208488;
  soma 0,0238488.
- Guarda-corpo (n 5; s 1; H 1,1; d 0,04): 5 montantes π·0,02²·1,06 = 0,00212π; corrimão (4·1 + 0,04)·0,04·0,04 =
  0,006464; soma 0,00212π + 0,006464 ≈ 0,0131242. Montantes em x = 0, 1, 2, 3, 4; corrimão centrado em x = 2.
"""
import json
import math

import pytest

from estructo.geometria import volumetria as gv
from estructo.modelo import biblioteca_parametrica as bp
from estructo.modelo import parametricos as pm

VOLUMES = {"Mesa": 0.0455, "Reservatório cilíndrico": 8 * math.pi / 3, "Pilar metálico I": 0.0238488,
           "Guarda-corpo": 0.00212 * math.pi + 0.006464}


@pytest.mark.parametrize("nome, volume", VOLUMES.items())
def test_exemplos_montam_com_o_volume_a_mao(nome, volume):
    definicao = bp.procurar(bp.exemplos(), nome)
    assert sum(gv.volume(o) for o in pm.instanciar(definicao)) == pytest.approx(volume, rel=1e-9)


def test_guarda_corpo_posicoes():
    objs = pm.instanciar(bp.procurar(bp.exemplos(), "Guarda-corpo"))
    montantes = [o for o in objs if o.tipo == "Cilindro"]
    assert [o.origem[0] for o in montantes] == pytest.approx([0, 1, 2, 3, 4])
    corrimao, = [o for o in objs if o.tipo == "Caixa"]
    assert corrimao.origem == pytest.approx((2.0, 0.0)) and corrimao.cota_base == pytest.approx(1.06)


def test_gravar_e_abrir(tmp_path):
    bib = bp.exemplos()
    caminho = tmp_path / ("escritorio" + bp.EXTENSAO)
    bp.gravar(bib, caminho)
    assert bp.abrir(caminho) == bib
    assert json.loads(caminho.read_text(encoding="utf-8"))["formato"] == bp.FORMATO


def test_arquivo_que_nao_existe_e_biblioteca_vazia(tmp_path):
    bib = bp.abrir(tmp_path / "nada.json")
    assert bib.itens == [] and "Mobiliário" in bib.categorias


@pytest.mark.parametrize("conteudo, trecho", [
    ("{", "Expecting"), ('{"formato": "outro"}', "não é"),
    ('{"formato": "estructo-parametricos", "versao_formato": 9}', "versão"),
    ('{"formato": "estructo-parametricos", "versao_formato": 1, "x": 1}', "desconhecidos"),
    ('{"formato": "estructo-parametricos", "versao_formato": 1, "itens": [{"categoria": "A"}]}', "itens[0]"),
    ('{"formato": "estructo-parametricos", "versao_formato": 1, "itens": [{"categoria": "A", "definicao": {}}]}',
     "itens[0]"),
])
def test_arquivo_ruim_e_recusado(tmp_path, conteudo, trecho):
    caminho = tmp_path / "ruim.json"
    caminho.write_text(conteudo, encoding="utf-8")
    with pytest.raises(bp.ArquivoInvalido, match=trecho.replace("[", r"\[").replace("]", r"\]")):
        bp.abrir(caminho)


def _arquivo_com(tmp_path, itens):
    caminho = tmp_path / "b.json"
    caminho.write_text(json.dumps({"formato": bp.FORMATO, "versao_formato": 1, "itens": itens}), encoding="utf-8")
    return caminho


def _mesa_json(**mudar):
    d = pm.para_json(bp.procurar(bp.exemplos(), "Mesa"))
    d.update(mudar)
    return d


@pytest.mark.parametrize("item, trecho", [
    ({"categoria": "A", "definicao": _mesa_json(parametros=[{"nome": "L", "valor": "abc"}])}, "itens\\[0\\]"),
    ({"categoria": "A", "definicao": _mesa_json(nome=None)}, "itens\\[0\\]"),
    ({"categoria": "", "definicao": _mesa_json()}, "mal formado"),
])
def test_arquivo_com_definicao_que_nao_monta_e_recusado(tmp_path, item, trecho):
    with pytest.raises(bp.ArquivoInvalido, match=trecho):
        bp.abrir(_arquivo_com(tmp_path, [item]))


def test_arquivo_com_nome_repetido_e_recusado(tmp_path):
    item = {"categoria": "A", "definicao": _mesa_json()}
    with pytest.raises(bp.ArquivoInvalido, match="repetido"):
        bp.abrir(_arquivo_com(tmp_path, [item, item]))


def test_arquivo_muito_aninhado_e_versao_booleana(tmp_path):
    caminho = tmp_path / "fundo.json"
    caminho.write_text("[" * 100000, encoding="utf-8")
    with pytest.raises(bp.ArquivoInvalido):
        bp.abrir(caminho)
    caminho.write_text(json.dumps({"formato": bp.FORMATO, "versao_formato": True}), encoding="utf-8")
    with pytest.raises(bp.ArquivoInvalido, match="versão"):
        bp.abrir(caminho)


def test_gravar_recusa_definicao_que_nao_monta(tmp_path):
    bib = bp.exemplos()
    bib.itens[0].definicao.partes[0].dimensoes["altura"] = "-1"
    with pytest.raises(ValueError, match="Mesa"):
        bp.gravar(bib, tmp_path / "x.json")
    assert not (tmp_path / "x.json").exists()


def test_adicionar_nome_unico_categoria_nova_e_remover():
    bib = bp.exemplos()
    mesa = bp.procurar(bib, "Mesa")
    item = bp.adicionar(bib, mesa, "Escritório")
    assert item.definicao.nome == "Mesa (2)" and "Escritório" in bib.categorias
    assert item.definicao is not mesa                                     # cópia: editar uma não muda a outra
    item.definicao.partes[0].dimensoes["altura"] = "0.1"
    assert mesa.partes[0].dimensoes["altura"] == "e"
    assert [d.nome for d in bp.da_categoria(bib, "Escritório")] == ["Mesa (2)"]
    bp.remover(bib, "Mesa (2)")
    assert bp.procurar(bib, "Mesa (2)") is None
    with pytest.raises(ValueError):
        bp.remover(bib, "Mesa (2)")
    with pytest.raises(ValueError):
        bp.adicionar(bib, pm.DefinicaoParametrica("Vazia"), "Gerais")    # sem partes


def test_importar_junta_com_sufixo():
    destino = bp.exemplos()
    nomes = bp.importar(destino, bp.exemplos())
    assert nomes[:4] == ["Mesa (2)", "Reservatório cilíndrico (2)", "Pilar metálico I (2)", "Guarda-corpo (2)"]
    assert len(destino.itens) == 2 * len(nomes) == 2 * len(bp.exemplos().itens)
