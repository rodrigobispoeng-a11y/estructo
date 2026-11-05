"""E.8: roteiros dos casos CT-01 a CT-04 e CT-C1 a CT-C5 e os rascunhos de manifesto.

Confere que cada rascunho em `docs/validacao/casos/manifestos/` é válido pelo esquema do E.5, está em
`rascunho`, não carrega nada que só existe depois de executar no TQS (build, módulos, arquivos,
commit, fonte de valor), aponta para um roteiro que existe e só usa referências de tolerância
definidas em `docs/validacao/TOLERANCIAS.md`. Nenhum valor do TQS existe nestes arquivos.
"""
import re
from pathlib import Path

import pytest

from estructo.modelo import PERFIL_NORMA_2014
from estructo.validacao import manifesto as mf

RAIZ = Path(__file__).resolve().parents[1]
CASOS = RAIZ / "docs" / "validacao" / "casos"
MANIFESTOS = sorted((CASOS / "manifestos").glob("*" + mf.EXTENSAO))
ESPERADOS = {"CT-01", "CT-02", "CT-03", "CT-04", "CT-C1", "CT-C2", "CT-C3", "CT-C4", "CT-C5"}


def _tolerancias_definidas() -> set[str]:
    texto = (RAIZ / "docs" / "validacao" / "TOLERANCIAS.md").read_text(encoding="utf-8")
    return set(re.findall(r"\|\s*(TOL-[A-Z0-9]+(?:-[A-Z0-9]+)*)\s*\|", texto))


def test_ha_um_rascunho_por_caso_do_e8():
    assert {mf.ler(p).id_caso for p in MANIFESTOS} == ESPERADOS
    assert len(MANIFESTOS) == len(ESPERADOS)


@pytest.mark.parametrize("caminho", MANIFESTOS, ids=lambda p: p.name)
def test_rascunho_valido_e_sem_dados_de_execucao(caminho):
    m = mf.ler(caminho)                                   # levanta ManifestoInvalido se inválido
    assert caminho.name == mf.nome_arquivo(m)
    assert m.estado == mf.RASCUNHO and m.revisao == 1
    assert (m.versao_tqs, m.papel, m.norma_tqs) == ("V22", mf.PRINCIPAL, mf.NORMA_TQS)
    assert m.perfil_norma_estructo == PERFIL_NORMA_2014
    assert m.compatibilizacao == mf.COMPATIBILIZADO
    # Nada que só existe depois da execução no TQS (PROTOCOLO 6.2; D-15 hipótese 5; D-19 P6).
    assert m.build_tqs == "" and m.modulos_tqs == () and m.arquivos == ()
    assert m.revisao_repositorio is None
    assert m.executado is None and m.conferido is None and m.aceito is None
    assert m.grandezas and all(g.fonte is None for g in m.grandezas)
    assert not mf.paridade_declarada(m)


@pytest.mark.parametrize("caminho", MANIFESTOS, ids=lambda p: p.name)
def test_rascunho_aponta_para_roteiro_existente_e_listado_no_indice(caminho):
    m = mf.ler(caminho)
    assert m.roteiro == f"docs/validacao/casos/{m.id_caso}.md"
    roteiro = RAIZ / m.roteiro
    assert roteiro.is_file()
    texto = roteiro.read_text(encoding="utf-8")
    assert f"manifestos/{caminho.name}" in texto           # o roteiro aponta de volta para o rascunho
    for g in m.grandezas:                                  # toda grandeza do manifesto aparece no roteiro
        base = g.id.split("-", 1)[1] if m.id_caso.startswith("CT-C") else g.id
        assert base in texto, f"{m.id_caso}: grandeza {g.id} não citada no roteiro"
    indice = (CASOS / "README.md").read_text(encoding="utf-8")
    assert f"({m.id_caso}.md)" in indice


@pytest.mark.parametrize("caminho", MANIFESTOS, ids=lambda p: p.name)
def test_tolerancias_referenciadas_existem_na_proposta(caminho):
    definidas = _tolerancias_definidas()
    assert "TOL-DECISAO" in definidas and "TOL-BARRA-M-ELEM" in definidas
    m = mf.ler(caminho)
    for g in m.grandezas:
        assert g.tolerancia_ref in definidas, f"{m.id_caso}/{g.id}: {g.tolerancia_ref}"
        # Casos elementares e calibradores são do domínio ELEM (TOLERANCIAS R10): nada de -EDIF/-ISOL.
        assert not g.tolerancia_ref.endswith(("-EDIF", "-ISOL")), g.id


@pytest.mark.parametrize("caminho", MANIFESTOS, ids=lambda p: p.name)
def test_parametros_citam_o_mapa_de_calibracao(caminho):
    m = mf.ler(caminho)
    for p in m.criterios + m.parametros_calibracao:
        assert re.match(r"^(PC-\d{2}(/PC-\d{2})*|—); ", p.equivalente_estructo), p.equivalente_estructo
    # Calibradores: as variantes ficam no mesmo manifesto, com prefixo no id (D-19 P5).
    if m.id_caso.startswith("CT-C"):
        prefixos = {g.id.split("-", 1)[0] for g in m.grandezas}
        assert "ref" in prefixos and len(prefixos) >= 2


def test_ct04_tem_caso_de_falha_de_mecanismo_como_decisao():
    """PLANEJAMENTO 19.3: CT-04 compara mecanismos e o mecanismo é caso de falha obrigatório."""
    m = mf.ler(CASOS / "manifestos" / "CT-04-r01.manifesto.json")
    decisoes = {g.id: g for g in m.grandezas if g.id.startswith("d-")}
    assert {"d-mecanismo", "d-resultado-liberado"} <= set(decisoes)
    for g in decisoes.values():
        assert g.tolerancia_ref == "TOL-DECISAO" and g.grandeza == "adimensional"
    assert decisoes["d-mecanismo"].local == "V1 de CT04D"   # mesma viga do roteiro (CT-04.md, seção 2)
    texto = (CASOS / "CT-04.md").read_text(encoding="utf-8")
    assert "não liberar nenhum" in texto and "recusar" in texto
