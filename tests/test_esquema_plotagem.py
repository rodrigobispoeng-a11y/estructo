"""J.14a Esquema de plotagem (pedido do Eng. Rodrigo, 11/11/2026 00h57, respostas de 01h06): formato .LAYER, padrão do
programa, sobreposição por edifício gravada no modelo, exportar e importar.

Oráculos: a paleta ACI dos CADs nas cores fixas (1 vermelho, 2 amarelo, 3 verde, 4 ciano, 5 azul, 6 magenta, 7 branco
no fundo escuro e preto no claro) e a regra das cores 10–249 (matiz (n//10 − 1)·15°): 10 = matiz 0° cheio = vermelho,
130 = matiz 180° cheio = ciano, 50 = 60° = amarelo; 250 cinza-escuro."""
import json

import pytest

from estructo.desenho import esquema_plotagem as ep


def test_paleta_aci():
    assert [ep.cor_aci(n) for n in range(1, 7)] == ["#FF0000", "#FFFF00", "#00FF00", "#00FFFF", "#0000FF", "#FF00FF"]
    assert ep.cor_aci(7) == "#FFFFFF" and ep.cor_aci(7, fundo_escuro=False) == "#000000"
    assert ep.cor_aci(10) == "#FF0000" and ep.cor_aci(130) == "#00FFFF" and ep.cor_aci(50) == "#FFFF00"
    assert ep.cor_aci(250) == "#333333"
    for n in (0, 256):
        with pytest.raises(ValueError):
            ep.cor_aci(n)


def test_padrao_completo_tres_estados_e_conversao():
    e = ep.padrao()
    for objeto, partes in ep.PARTES.items():
        for parte in partes:
            assert set(e.partes[objeto][parte]) == set(ep.ESTADOS)
    assert sorted(e.conversao) == list(range(1, 256))
    # o exemplo da viga (pedido de 00h57): verificação mostra nós, eixo e apoio; fôrmas só faces, título e dimensão
    for parte in ("no", "eixo", "apoio"):
        assert e.propriedades("Viga", parte, "verificacao").visivel
        assert not e.propriedades("Viga", parte, "formas").visivel
    for parte in ("face", "titulo", "dimensao"):
        assert e.propriedades("Viga", parte, "formas").visivel
    # fôrmas: o nível vira pena impressa; o pilar sai mais grosso que a viga
    pilar = e.pena_impressa(e.propriedades("Pilar", "contorno", "formas").nivel)
    viga = e.pena_impressa(e.propriedades("Viga", "face", "formas").nivel)
    assert pilar.espessura_mm > viga.espessura_mm and pilar.cor == "#000000"
    assert ep.padrao() is not ep.padrao()                         # cópia: quem mexe não estraga o padrão


def test_sobreposicao_do_edificio_guarda_so_o_que_muda():
    e = ep.padrao()
    e.partes["Viga"]["eixo"]["formas"].visivel = True
    e.partes["Viga"]["eixo"]["formas"].estilo_linha = "Tracejada"
    e.conversao[2].espessura_mm = 0.40
    sob = ep.diferencas(ep.padrao(), e)
    assert sob == {"partes": {"Viga": {"eixo": {"formas": {"visivel": True, "estilo_linha": "Tracejada"}}}},
                   "conversao": {"2": {"cor": "#000000", "espessura_mm": 0.40}}}
    json.dumps(sob)                                               # vai para o modelo como JSON
    volta = ep.do_edificio(sob)
    assert volta.propriedades("Viga", "eixo", "formas").estilo_linha == "Tracejada"
    assert volta.pena_impressa(2).espessura_mm == 0.40
    assert ep.diferencas(ep.padrao(), ep.padrao()) == {}


def test_erros_listados_juntos():
    ruim = {"partes": {"Viga": {"face": {"formas": {"nivel": 300, "estilo_linha": "Ondulada"}},
                                "asa": {}}, "Foguete": {}},
            "conversao": {"0": {"cor": "#000000", "espessura_mm": 0.1}, "5": {"cor": "preto", "espessura_mm": 9}},
            "extra": 1}
    with pytest.raises(ep.EsquemaInvalido) as erro:
        ep.do_edificio(ruim)
    texto = str(erro.value)
    for trecho in ("nivel: inteiro de 1 a 255", "estilo_linha", "partes.Viga.asa", "partes.Foguete",
                   "conversao.0", "conversao.5.cor", "conversao.5.espessura_mm", "extra"):
        assert trecho in texto
    assert ep.validar_sobreposicao({}) == [] and ep.validar_sobreposicao(ruim)
    assert ep.validar_sobreposicao([]) == ["esquema de plotagem: esperado objeto"]


def test_exportar_e_importar_entre_usuarios(tmp_path):
    e = ep.padrao()
    e.partes["Pilar"]["titulo"]["modelador"].nivel = 30
    arquivo = ep.exportar(e, tmp_path / "escritorio.LAYER")
    dados = json.loads(arquivo.read_text(encoding="utf-8"))
    assert dados["formato"] == ep.FORMATO and dados["versao"] == ep.VERSAO
    assert ep.importar(arquivo) == {"partes": {"Pilar": {"titulo": {"modelador": {"nivel": 30}}}}}
    (tmp_path / "quebrado.LAYER").write_text("{", encoding="utf-8")
    with pytest.raises(ep.EsquemaInvalido, match="JSON"):
        ep.importar(tmp_path / "quebrado.LAYER")


def test_edificio_grava_e_valida_o_esquema(tmp_path):
    from estructo.modelo import Obra, Projeto, validar
    from estructo.modelo import arquivo
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    ed.esquema_plotagem = {"partes": {"Laje": {"titulo": {"formas": {"nivel": 4}}}}}
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    assert not [p for p in validar(projeto) if "esquema" in p.caminho]
    destino = arquivo.salvar(projeto, tmp_path / "x.estr")
    lido = arquivo.abrir(destino)
    assert lido.edificios[0].esquema_plotagem == ed.esquema_plotagem
    ed.esquema_plotagem = {"partes": {"Laje": {"titulo": {"formas": {"nivel": 0}}}}}
    assert [p for p in validar(projeto) if p.caminho.endswith("esquema_plotagem")]


def test_esquema_fora_das_assinaturas_do_modelo():
    """Revisor J.14a: trocar o esquema de plotagem é desenho (D-16): não muda a assinatura do edifício nem o hash."""
    from estructo import processamento as pr
    from estructo.modelo import Obra, Projeto, revisoes
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    antes, conteudo = pr.assinatura_edificio(ed), revisoes.calcular_hash(projeto, ed)
    ed.esquema_plotagem = {"partes": {"Laje": {"titulo": {"formas": {"nivel": 4}}}}}
    assert pr.assinatura_edificio(ed) == antes
    assert revisoes.calcular_hash(projeto, ed) == conteudo


def test_leitura_robusta():
    assert ep.validar_sobreposicao({"conversao": {"5": {"cor": "#000000", "espessura_mm": 10 ** 400}}})
    assert ep.validar_sobreposicao({"conversao": {" 5": {"cor": "#000000", "espessura_mm": 0.2}}})
    erros = ep.validar_sobreposicao({"partes": {"Viga": {"face": {"formas": {"estilo_linha": "a; b"}}}}})
    assert len(erros) == 1 and "a; b" in erros[0]


def test_importar_recusa_o_que_nao_e_esquema(tmp_path):
    (tmp_path / "outro.LAYER").write_text('{"penas": {}}', encoding="utf-8")
    with pytest.raises(ep.EsquemaInvalido, match="não é um esquema"):
        ep.importar(tmp_path / "outro.LAYER")
    with pytest.raises(ep.EsquemaInvalido, match="ler"):
        ep.importar(tmp_path / "nao-existe.LAYER")
