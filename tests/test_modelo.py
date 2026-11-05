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
    (lambda p: setattr(p.edificios[0].pavimentos[1], "altura", 0.0), "edificios[0].pavimentos[1].altura"),
    (lambda p: setattr(p.edificios[0].pavimentos[2], "cota", 3.0), "edificios[0].pavimentos[2].cota"),
    (lambda p: setattr(p.edificios[0].pavimentos[2], "nome", "Tipo"), "edificios[0].pavimentos[2].nome"),
    (lambda p: setattr(p.edificios[0].pavimentos[0], "tipo", "Garagem"), "edificios[0].pavimentos[0].tipo"),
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
    dados["projeto"]["edificios"][0]["pavimentos"][0]["pe_direito"] = 3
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


@pytest.mark.parametrize("trrf", [True, False])
def test_trrf_booleano_e_erro(trrf):
    # bool é subclasse de int em Python; True/False não são minutos.
    projeto = projeto_exemplo()
    projeto.incendio.trrf = trrf
    projeto.incendio.origem_trrf = "NBR 14432"
    assert "incendio.trrf" in _caminhos(validar(projeto))


@pytest.mark.parametrize("valor", [[], "x", 3])
def test_projeto_com_tipo_errado_e_recusado(valor):
    dados = para_dicionario(projeto_exemplo())
    dados["projeto"] = valor
    with pytest.raises(ArquivoInvalido, match="projeto: esperado objeto"):
        de_dicionario(dados)


def test_projeto_fora_de_utf8_e_recusado(tmp_path):
    ruim = tmp_path / "latin1.estructo.json"
    ruim.write_bytes('{"obra": "Manaus ç"}'.encode("latin-1"))
    with pytest.raises(ArquivoInvalido, match="UTF-8"):
        abrir(ruim)


# --- C.9.1: modelo estrutural do edifício (só dado de entrada) ---------------------------------

def test_modelo_estrutural_padrao_e_iv():
    # Padrão decidido pelo Eng. Rodrigo (DUVIDAS D-05): Modelo IV, o primeiro a ser validado (PLANEJAMENTO R3).
    from estructo.modelo import (
        DESCRICOES_MODELO, MODELO_ESTRUTURAL_PADRAO, MODELO_IV, MODELO_VI, MODELOS_ESTRUTURAIS,
    )
    assert MODELOS_ESTRUTURAIS == ("IV", "VI")
    assert MODELO_ESTRUTURAL_PADRAO == MODELO_IV == "IV"
    assert Edificio().modelo_estrutural == "IV"
    assert Edificio("Torre", "", [], [], []).modelo_estrutural == "IV"   # chamadas posicionais antigas
    assert set(DESCRICOES_MODELO) == {MODELO_IV, MODELO_VI}
    assert "grelha" in DESCRICOES_MODELO[MODELO_IV] and "pórtico" in DESCRICOES_MODELO[MODELO_IV]
    assert "global" in DESCRICOES_MODELO[MODELO_VI] and "horizonta" in DESCRICOES_MODELO[MODELO_VI]


@pytest.mark.parametrize("valor", ["IV", "VI"])
def test_modelo_estrutural_valido(valor):
    projeto = projeto_exemplo()
    projeto.edificios[0].modelo_estrutural = valor
    assert _caminhos(validar(projeto)) == set()


@pytest.mark.parametrize("valor", ["V", "iv", "", None, 4])
def test_modelo_estrutural_desconhecido_e_erro(valor):
    projeto = projeto_exemplo()
    projeto.edificios.append(Edificio("Torre B", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")]))
    projeto.edificios[1].modelo_estrutural = valor
    assert _caminhos(validar(projeto)) == {"edificios[1].modelo_estrutural"}
    assert projeto.incompleto()


def test_modelo_estrutural_ida_e_volta(tmp_path):
    projeto = projeto_exemplo()
    projeto.edificios[0].modelo_estrutural = "VI"
    caminho = salvar(projeto, tmp_path / "vi.estructo.json")
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    assert dados["projeto"]["edificios"][0]["modelo_estrutural"] == "VI"
    reaberto = abrir(caminho)
    assert reaberto == projeto and reaberto.edificios[0].modelo_estrutural == "VI"


def test_arquivo_antigo_sem_modelo_estrutural_abre_com_padrao():
    dados = para_dicionario(projeto_exemplo())
    del dados["projeto"]["edificios"][0]["modelo_estrutural"]   # arquivo gravado antes do C.9.1
    reaberto = de_dicionario(dados)
    assert reaberto.edificios[0].modelo_estrutural == "IV"
    assert _caminhos(validar(reaberto)) == set()


def test_arquivo_com_modelo_estrutural_desconhecido_abre_e_acusa_na_validacao():
    # Mesmo critério de norma e tipo de pavimento: o arquivo é lido como está e `validar` aponta o
    # campo (projeto incompleto), sem adivinhar um valor.
    dados = para_dicionario(projeto_exemplo())
    dados["projeto"]["edificios"][0]["modelo_estrutural"] = "VII"
    reaberto = de_dicionario(dados)
    assert reaberto.edificios[0].modelo_estrutural == "VII"
    assert "edificios[0].modelo_estrutural" in _caminhos(validar(reaberto))
    assert reaberto.incompleto()
