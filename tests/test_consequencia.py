"""C.9.5: classe de consequência, ATP e vida útil de projeto no edifício. Só domínio, sem Qt.

Oráculo (regras tiradas à mão dos itens da NBR 6118:2023/Em1:2026, sem texto da norma):
  5.3.3  dúvida sobre a classe        → padrão CC3
  5.3.5  dispensa da ATP              → só CC1/CC2, com acordo registrado (justificativa)
         CC3 dispensada               → ERRO; dispensa sem justificativa → ERRO
  5.3.6  avaliador da ATP             → sem responsável e sem dispensa → AVISO (pendência de projeto)
  6.2.4  vida útil de projeto 50 anos → padrão 50; outro valor → AVISO; não inteiro ou ≤ 0 → ERRO
  Perfil "NBR 6118:2014 (só validação)": 5.3 e 6.2.4 não existem na 2014 → nenhum problema
  normativo desses itens (só integridade dos dados: classe desconhecida, vida útil inválida).
"""
import json

import pytest

from estructo.modelo import (
    AVISO, ERRO, Edificio, Incendio, Obra, PERFIS_NORMA, Projeto, novo_edificio, validar,
)
from estructo.modelo.arquivo_provisorio import abrir, de_dicionario, para_dicionario, salvar
from estructo.normas.consequencia_6118 import (
    CLASSE_CONSEQUENCIA_PADRAO, CLASSES_ATP_DISPENSAVEL, CLASSES_CONSEQUENCIA, RESUMO_CASOS_TIPICOS,
    VIDA_UTIL_PROJETO_PADRAO_ANOS, atp_pode_ser_dispensada,
)

B = "edificios[0]"


def _projeto(e: Edificio, norma: str = PERFIS_NORMA[0]) -> Projeto:
    return Projeto(obra=Obra(nome="Obra", autores=["Eng. Rodrigo"]), edificios=[e],
                   incendio=Incendio(60, "exemplo de teste"), norma=norma)


def _edificio(**kw) -> Edificio:
    e = novo_edificio("Torre", agora="2026-11-05T14:30:00")
    for k, v in kw.items():
        setattr(e, k, v)
    return e


def _caminhos(problemas, severidade):
    return {p.caminho for p in problemas if p.severidade == severidade}


def _campos_c95(problemas, severidade):
    nomes = ("classe_consequencia", "atp_", "vida_util")
    return {c for c in _caminhos(problemas, severidade) if any(n in c for n in nomes)}


# --- constantes ---------------------------------------------------------------------------------

def test_constantes_publicas():
    assert CLASSES_CONSEQUENCIA == ("CC1", "CC2", "CC3")
    assert CLASSE_CONSEQUENCIA_PADRAO == "CC3"                 # 5.3.3
    assert CLASSES_ATP_DISPENSAVEL == ("CC1", "CC2")            # 5.3.5
    assert VIDA_UTIL_PROJETO_PADRAO_ANOS == 50                  # 6.2.4
    assert set(RESUMO_CASOS_TIPICOS) == set(CLASSES_CONSEQUENCIA)
    for texto in RESUMO_CASOS_TIPICOS.values():
        assert "NBR 6118:2023/Em1:2026, tabela 5.1" in texto
    assert [atp_pode_ser_dispensada(c) for c in ("CC1", "CC2", "CC3", "CC4")] == [True, True, False, False]


# --- padrões ------------------------------------------------------------------------------------

def test_padroes_do_dataclass_e_do_novo_edificio():
    for e in (Edificio(), novo_edificio()):
        assert e.classe_consequencia == "CC3"
        assert e.atp_responsavel == ""
        assert e.atp_dispensada is False
        assert e.atp_justificativa_dispensa == ""
        assert e.vida_util_projeto_anos == 50


def test_edificio_novo_sem_erro_e_so_aviso_de_responsavel():
    p = validar(_projeto(_edificio()))
    assert _campos_c95(p, ERRO) == set()
    assert _campos_c95(p, AVISO) == {f"{B}.atp_responsavel"}


def test_responsavel_informado_sem_problemas():
    p = validar(_projeto(_edificio(atp_responsavel="Eng. Avaliador")))
    assert _campos_c95(p, ERRO) == _campos_c95(p, AVISO) == set()


# --- classe -------------------------------------------------------------------------------------

@pytest.mark.parametrize("classe", ["CC0", "CC4", "cc3", "", None])
def test_classe_desconhecida_e_erro(classe):
    p = validar(_projeto(_edificio(classe_consequencia=classe, atp_responsavel="X")))
    assert f"{B}.classe_consequencia" in _caminhos(p, ERRO)


@pytest.mark.parametrize("classe", ["CC1", "CC2", "CC3"])
def test_classes_validas(classe):
    p = validar(_projeto(_edificio(classe_consequencia=classe, atp_responsavel="X")))
    assert _campos_c95(p, ERRO) == set()


# --- dispensa da ATP (5.3.5) --------------------------------------------------------------------

def test_dispensa_em_cc3_e_erro():
    p = validar(_projeto(_edificio(classe_consequencia="CC3", atp_dispensada=True,
                                   atp_justificativa_dispensa="acordo com o contratante")))
    assert f"{B}.atp_dispensada" in _caminhos(p, ERRO)


@pytest.mark.parametrize("classe", ["CC1", "CC2"])
def test_dispensa_em_cc1_cc2_com_justificativa_ok(classe):
    p = validar(_projeto(_edificio(classe_consequencia=classe, atp_dispensada=True,
                                   atp_justificativa_dispensa="Acordo registrado em ata de 05/11/2026")))
    assert _campos_c95(p, ERRO) == set()
    # dispensada: falta de responsável não é pendência
    assert _campos_c95(p, AVISO) == set()


@pytest.mark.parametrize("justificativa", ["", "   "])
def test_dispensa_sem_justificativa_e_erro(justificativa):
    p = validar(_projeto(_edificio(classe_consequencia="CC2", atp_dispensada=True,
                                   atp_justificativa_dispensa=justificativa)))
    assert f"{B}.atp_justificativa_dispensa" in _caminhos(p, ERRO)


def test_responsavel_em_branco_e_aviso_nao_erro():
    p = validar(_projeto(_edificio(atp_responsavel="   ")))
    assert f"{B}.atp_responsavel" in _caminhos(p, AVISO)
    assert f"{B}.atp_responsavel" not in _caminhos(p, ERRO)


@pytest.mark.parametrize("campo,valor", [("atp_responsavel", 3), ("atp_justificativa_dispensa", None),
                                         ("atp_dispensada", "sim"), ("atp_dispensada", 1)])
def test_tipos_errados_sao_erro(campo, valor):
    p = validar(_projeto(_edificio(**{campo: valor})))
    assert f"{B}.{campo}" in _caminhos(p, ERRO)


# --- vida útil (6.2.4) --------------------------------------------------------------------------

@pytest.mark.parametrize("valor", [0, -50, 50.0, 49.5, True, "50", None])
def test_vida_util_invalida_e_erro(valor):
    p = validar(_projeto(_edificio(vida_util_projeto_anos=valor, atp_responsavel="X")))
    assert f"{B}.vida_util_projeto_anos" in _caminhos(p, ERRO)


@pytest.mark.parametrize("valor", [1, 25, 75, 100])
def test_vida_util_diferente_de_50_e_aviso(valor):
    p = validar(_projeto(_edificio(vida_util_projeto_anos=valor, atp_responsavel="X")))
    assert _campos_c95(p, ERRO) == set()
    avisos = [x for x in p if x.severidade == AVISO and x.caminho == f"{B}.vida_util_projeto_anos"]
    assert len(avisos) == 1 and "6.2.4" in avisos[0].mensagem and "50" in avisos[0].mensagem


# --- perfil 2014 --------------------------------------------------------------------------------

def test_perfil_2014_sem_avisos_nem_regras_da_atp():
    norma_2014 = PERFIS_NORMA[1]
    assert "2014" in norma_2014
    # sem responsável, vida útil 75 e dispensa em CC3 sem justificativa: nada disso existe na 2014
    e = _edificio(vida_util_projeto_anos=75, atp_dispensada=True, atp_justificativa_dispensa="")
    p = validar(_projeto(e, norma_2014))
    assert _campos_c95(p, AVISO) == set()
    assert _campos_c95(p, ERRO) == set()
    # o mesmo edifício no perfil 2026 acusa
    p26 = validar(_projeto(e))
    assert {f"{B}.atp_dispensada", f"{B}.atp_justificativa_dispensa"} <= _caminhos(p26, ERRO)
    assert f"{B}.vida_util_projeto_anos" in _caminhos(p26, AVISO)


def test_perfil_2014_mantem_integridade_dos_dados():
    e = _edificio(classe_consequencia="CC9", vida_util_projeto_anos=0)
    p = validar(_projeto(e, PERFIS_NORMA[1]))
    assert {f"{B}.classe_consequencia", f"{B}.vida_util_projeto_anos"} <= _caminhos(p, ERRO)


# --- arquivo provisório ---------------------------------------------------------------------------

def test_ida_e_volta(tmp_path):
    e = _edificio(classe_consequencia="CC2", atp_responsavel="Eng. Avaliador", atp_dispensada=True,
                  atp_justificativa_dispensa="Acordo em contrato, cláusula 7", vida_util_projeto_anos=75)
    projeto = _projeto(e)
    caminho = salvar(projeto, tmp_path / "p.estructo.json")
    lido = abrir(caminho).edificios[0]
    assert (lido.classe_consequencia, lido.atp_responsavel, lido.atp_dispensada,
            lido.atp_justificativa_dispensa, lido.vida_util_projeto_anos) == (
        "CC2", "Eng. Avaliador", True, "Acordo em contrato, cláusula 7", 75)
    bruto = json.loads(caminho.read_text(encoding="utf-8"))["projeto"]["edificios"][0]
    assert bruto["classe_consequencia"] == "CC2" and bruto["vida_util_projeto_anos"] == 75


def test_arquivo_antigo_abre_com_padroes():
    dados = para_dicionario(_projeto(_edificio()))
    for campo in ("classe_consequencia", "atp_responsavel", "atp_dispensada",
                  "atp_justificativa_dispensa", "vida_util_projeto_anos"):
        del dados["projeto"]["edificios"][0][campo]
    e = de_dicionario(dados).edificios[0]
    assert (e.classe_consequencia, e.atp_responsavel, e.atp_dispensada,
            e.atp_justificativa_dispensa, e.vida_util_projeto_anos) == ("CC3", "", False, "", 50)
