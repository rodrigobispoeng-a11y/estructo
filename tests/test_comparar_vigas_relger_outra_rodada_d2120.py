"""D-2120 (12/12/2026, OBRA-8 04-TIPO_02): o RELGER.LST guarda a última rodada do CAD/Vigas (D-1214) e pode ser de
outro processamento que a VGESFS. Na OBRA-8 o RELGER de todas as plantas é de 30/09 a 07/10/2026 e a VGESFS (e o
pórtico FOR0001) de 11/11/2026: as reações do próprio RELGER não batem com as da VGESFS (V320, apoio P21: RELGER
máx 36,365 tf × VGESFS −13,388 tf). Flexão e cisalhamento do RELGER, então, não são o aço dos esforços comparados:
as linhas ficam «informativo» com o motivo, sem contar dentro nem fora (hipótese: data do cabeçalho «Projeto:» de
cada listagem, a mais antiga é a de outra rodada).

Listagens SINTÉTICAS (as do teste T.12a com a data no cabeçalho); nada do TQS entra no repositório.
"""
from __future__ import annotations

from datetime import date

from estructo.tqs import comparar_vigas as cv
from estructo.tqs import resultados_vigas as rv
from tests.test_tqs_resultados_vigas import RELGER, _vgesfs, _viga_estructo


def _com_data(texto: str, data: str) -> str:
    linhas = texto.split("\n")
    i = next(k for k, l in enumerate(linhas) if "Projeto:" in l or "R E L G E R" in l)
    if "Projeto:" not in linhas[i]:                    # o RELGER do T.12a não tem a linha do projeto
        linhas.insert(i + 1, f"     T   Q   S        Projeto: 0001 - Tipo                                  {data}")
    else:
        linhas[i] = linhas[i].rstrip() + f"                                   {data}"
    return "\n".join(linhas)


def test_data_do_cabecalho_das_listagens():
    assert rv.data_da_listagem(_com_data(_vgesfs(), "11/11/26")) == date(2026, 11, 11)
    assert rv.data_da_listagem(_com_data(RELGER, "06/10/26")) == date(2026, 10, 6)
    assert rv.ler_relger(_com_data(RELGER, "06/10/26")).data == date(2026, 10, 6)
    assert rv.data_da_listagem(_vgesfs()) is None          # sem data: nada a conferir


def _pasta(tmp_path, data_vg, data_rg):
    (tmp_path / "Tipo" / "VIGAS").mkdir(parents=True)
    (tmp_path / "Tipo" / "VIGAS" / "VGESFS.LST").write_text(_com_data(_vgesfs(), data_vg), encoding="latin-1")
    (tmp_path / "Tipo" / "VIGAS" / "RELGER.LST").write_text(_com_data(RELGER, data_rg), encoding="latin-1")
    return tmp_path


def test_relger_de_outra_rodada_fica_informativo(tmp_path):
    esf, relger, avisos = cv.ler_planta(_pasta(tmp_path, "11/11/26", "06/10/26"), "Tipo")
    assert relger.outra_rodada and "06/10/2026" in relger.outra_rodada and "11/11/2026" in relger.outra_rodada
    assert any("D-2120" in a for a in avisos)
    # aço do Estructo 20 % acima: com o RELGER da mesma rodada seria «fora»; de outra rodada não conta
    vp = _viga_estructo()
    vp.dimensionamento.flexao[0].resultado.as_adotada = 2.10 * 1.2
    c = cv.comparar_viga(esf["V1"], vp, relger)
    por = {x.grandeza: x for x in c.linhas}
    for g in ("As vão (+)", "Vsd máx", "Asw calc. (cis. + torção)", "Asw mín."):
        assert por[g].situacao == cv.INFO and "outra rodada" in por[g].criterio, g
    assert por["As vão (+)"].tqs == 2.10 and por["As vão (+)"].estructo > 2.5      # os valores continuam à vista
    assert por["Mk+ máx"].situacao == cv.OK and por["R máx P1"].situacao == cv.OK   # esforços da VGESFS contam
    assert c.fora == 0


def test_relger_da_mesma_rodada_continua_contando(tmp_path):
    esf, relger, avisos = cv.ler_planta(_pasta(tmp_path, "11/11/26", "11/11/26"), "Tipo")
    assert relger.outra_rodada == "" and avisos == []
    vp = _viga_estructo()
    vp.dimensionamento.flexao[0].resultado.as_adotada = 2.10 * 1.2
    por = {x.grandeza: x for x in cv.comparar_viga(esf["V1"], vp, relger).linhas}
    assert por["As vão (+)"].situacao == cv.FORA
