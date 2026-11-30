"""C.1: modelo de domínio mínimo, validação, revisão e arquivo provisório."""
import json
import math

import pytest

from estructo.modelo import (
    AVISO, ERRO, Criterio, Edificio, Material, Obra, Pavimento, Projeto, Secao, validar,
)
from estructo.modelo.arquivo_provisorio import (
    FORMATO, VERSAO_FORMATO, ArquivoInvalido, abrir, de_dicionario, para_dicionario, salvar,
)


def projeto_exemplo() -> Projeto:
    return Projeto(
        obra=Obra(nome="Obra de teste", cidade="Manaus", uf="AM", autores=["Eng. Rodrigo"]),
        norte=math.radians(15.0),
        edificios=[Edificio("Torre A", pavimentos=[
            Pavimento("Térreo", 0.0, 3.0, "Térreo"),
            Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8),
            Pavimento("Cobertura", 26.04, 3.0, "Cobertura"),
        ])],
        materiais=[Material("C30", "concreto", 30.0, origens={"resistencia": "usuário"}),
                   Material("CA-50", "aço passivo", 500.0, 210000.0, 78.5)],
        secoes=[Secao("V 20x60", "retangular", {"b": 0.20, "h": 0.60})],
        criterios=[Criterio("gama_c", 1.5, "escritório", autor="Eng. Rodrigo", data="05/11/2026")],
    )


def _caminhos(problemas, severidade=ERRO):
    return {p.caminho for p in problemas if p.severidade == severidade}


def test_projeto_exemplo_valido():
    projeto = projeto_exemplo()
    assert _caminhos(validar(projeto)) == set()
    assert not projeto.incompleto()


def test_projeto_vazio_e_incompleto_mas_existe():
    projeto = Projeto()
    caminhos = _caminhos(validar(projeto))
    assert {"obra.nome", "edificios"} <= caminhos
    assert "obra.autores" in _caminhos(validar(projeto), AVISO)
    assert projeto.incompleto()


def test_ids_persistentes_e_unicos():
    projeto = projeto_exemplo()
    ids = projeto.todos_os_ids()
    assert len(ids) == len(set(ids))
    pav = projeto.edificios[0].pavimentos[1]
    id_antes = pav.id
    pav.nome = "Tipo 1"
    assert pav.id == id_antes


def test_id_repetido_e_erro():
    projeto = projeto_exemplo()
    projeto.materiais[1].id = projeto.materiais[0].id
    assert "id" in _caminhos(validar(projeto))


@pytest.mark.parametrize("mexer,caminho", [
    (lambda p: setattr(p.edificios[0].pavimentos[1], "pe_direito", 0.0), "edificios[0].pavimentos[1].pe_direito"),
    (lambda p: setattr(p.edificios[0].pavimentos[2], "cota", 3.0), "edificios[0].pavimentos[2].cota"),
    (lambda p: setattr(p.edificios[0].pavimentos[2], "nome", "Tipo"), "edificios[0].pavimentos[2].nome"),
    (lambda p: setattr(p.edificios[0].pavimentos[0], "tipo", "Galpão"), "edificios[0].pavimentos[0].tipo"),
    (lambda p: setattr(p.edificios[0].pavimentos[1], "repeticoes", 0), "edificios[0].pavimentos[1].repeticoes"),
    (lambda p: setattr(p.materiais[0], "resistencia", -30.0), "materiais[0].resistencia"),
    (lambda p: setattr(p.materiais[0], "tipo", "madeira"), "materiais[0].tipo"),
    (lambda p: setattr(p.materiais[1], "modulo", float("nan")), "materiais[1].modulo"),
    (lambda p: p.secoes[0].parametros.__setitem__("h", 0.0), "secoes[0].parametros.h"),
    (lambda p: setattr(p, "norma", "ACI 318"), "norma"),
])
def test_validacao_aponta_o_campo(mexer, caminho):
    projeto = projeto_exemplo()
    mexer(projeto)
    assert caminho in _caminhos(validar(projeto))


def test_revisao_sobe():
    projeto = Projeto()
    assert projeto.registrar_alteracao() == 1
    assert projeto.registrar_alteracao() == 2


def test_ida_e_volta_pelo_arquivo(tmp_path):
    projeto = projeto_exemplo()
    projeto.registrar_alteracao()
    caminho = salvar(projeto, tmp_path / "obra.estructo.json")
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    assert dados["formato"] == FORMATO and dados["versao_formato"] == VERSAO_FORMATO
    assert "provisório" in dados["aviso"] and dados["incompleto"] is False
    reaberto = abrir(caminho)
    assert reaberto == projeto
    assert reaberto.edificios[0].pavimentos[1].id == projeto.edificios[0].pavimentos[1].id


def test_projeto_incompleto_pode_ser_salvo(tmp_path):
    caminho = salvar(Projeto(), tmp_path / "vazio.estructo.json")
    assert json.loads(caminho.read_text(encoding="utf-8"))["incompleto"] is True
    assert abrir(caminho).incompleto()


def test_arquivo_estranho_e_recusado(tmp_path):
    with pytest.raises(ArquivoInvalido, match="não é um arquivo"):
        de_dicionario({"formato": "outro"})
    dados = para_dicionario(projeto_exemplo())
    dados["versao_formato"] = 99
    with pytest.raises(ArquivoInvalido, match="versão de formato 99"):
        de_dicionario(dados)
    dados = para_dicionario(projeto_exemplo())
    dados["projeto"]["edificios"][0]["pavimentos"][0]["pe_direito_livre"] = 3
    with pytest.raises(ArquivoInvalido, match="campos desconhecidos"):
        de_dicionario(dados)
    ruim = tmp_path / "ruim.json"
    ruim.write_text("{nao é json", encoding="utf-8")
    with pytest.raises(ArquivoInvalido, match="JSON inválido"):
        abrir(ruim)


def test_salvar_e_atomico(tmp_path, monkeypatch):
    caminho = salvar(projeto_exemplo(), tmp_path / "obra.estructo.json")
    original = caminho.read_text(encoding="utf-8")
    projeto = projeto_exemplo()
    projeto.norte = float("nan")  # json com allow_nan=False falha antes de trocar o arquivo
    with pytest.raises(ValueError):
        salvar(projeto, caminho)
    assert caminho.read_text(encoding="utf-8") == original
    assert list(tmp_path.glob("*.tmp")) == []


def test_projeto_salvo_com_nome_antigo_da_norma_abre_no_perfil_atual(tmp_path):
    # D.0: o perfil "NBR 6118:2026" virou "NBR 6118:2023 + Emenda 2026" (DUVIDAS D-10)
    import json
    from estructo.modelo import PERFIS_NORMA, arquivo_provisorio
    caminho = tmp_path / ("p" + arquivo_provisorio.EXTENSAO)
    arquivo_provisorio.salvar(projeto_exemplo(), caminho)
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    dados["projeto"]["norma"] = "NBR 6118:2026"
    caminho.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    lido = arquivo_provisorio.abrir(caminho)
    assert lido.norma == "NBR 6118:2023 + Emenda 2026" == PERFIS_NORMA[0]
    assert not [p for p in validar(lido) if p.caminho == "norma"]


def test_norma_desconhecida_continua_erro():
    projeto = projeto_exemplo()
    projeto.norma = "NBR 6118:2026"   # o nome antigo só é aceito na leitura do arquivo
    assert "norma" in _caminhos(validar(projeto))
