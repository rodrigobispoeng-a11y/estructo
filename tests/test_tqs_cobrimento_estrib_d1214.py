"""D-1214 (07/12/2026, achado C10 da VI.10b8): o cobrimento das vigas que o RELGER.LST não lista vem do ESTRIB.LST e,
sem ele, do cobrimento de vigas dos critérios do edifício do TQS (`beamCover` do volta.json). Arquivos inventados no
formato levantado nas obras reais (V22.13.2, só leitura); oráculos à mão no próprio teste: X cm → X/100 m."""
import pytest

from estructo.tqs.edificio_pasta import importar, ler_pasta
from estructo.tqs.resultados_vigas import CobrimentoEstrib, ler_estrib_cobrimentos
from estructo.tqs.volta import FORMATO
from tests.test_tqs_edificio_pasta import pasta  # noqa: F401  (fixture: plantas Fundacao e Cobertura, vigas VT1/VT2)

CAB = ("ESCRITORIO                                E S T R I B  - Dimensionamento de vigas ao cisal  (V22.13.2   )     "
       "Pg   1\n     T   Q   S        Projeto: 0004 - Cobertura                                       01/06/26\n"
       "               CONCRETO - FCK =  300.0 KGF/CM2      ---      ACO - FYK = 5000.0 KGF/CM2\n\n")


def _viga(numero, nome, adicional, cob):
    return (f"       VIGA= {numero:>5} - {nome:<8}" + " " * 57 + f"-COBR.SUPER.DIFER.= {adicional:.1f} CM "
            f"-COBR.= {cob:.1f} CM\n" + "-" * 130 + "\n\n"
            " VAO= 1  - COMPRIMENTO= 2.20 M - LARGURA= 0.14 M - ALTURA= 0.30 M\n"
            "   7 - 110       5.0 16.1(24) 2    6.3 16.1(38) 2    8.0 16.1(62) 2         1.6   2.7  19.1        "
            "5.0    15.0    2     0.0  0.0\n\n")


def _relger(*vigas):
    return ("CLIENTE   R E L G E R   -  Relatorio geral de vigas         (V22.13.2   )     Pg   1\n"
            "Cob       : Cobrimento                     / TpS       : Tipo da Secao\n"
            "FSp.Ex    : Distancia Face Superior   Eixo / FLt.Ex    : Distancia Face Lateral ao Eixo / Cob/S   : "
            "Cobrim/Cobr.superior adicional\n"
            + "".join(f"Viga=  {n:>3}  {nome:<8}                       Eng.E=Nao /Eng.D=Nao /Repet= 1 /NAnd= 1 /Red V "
                      f"Ext=Nao /Fat.Alt=1.00 /Cob/S={c:.1f} 0.0 CM\n" for n, nome, c in vigas))


def _cobs(e):
    return {v.nome: v.cobrimento for p in e.pavimentos for v in p.vigas}


def test_ler_estrib_cobrimentos():
    """Cabeçalho de cada viga do ESTRIB: «VIGA= 101 - V101 ... -COBR.SUPER.DIFER.= 0.0 CM -COBR.= 2.0 CM»; o nome
    é o título (VIGA= 901 - VP201). Linhas de trecho e a do projeto («Cobertura») não entram."""
    texto = CAB + _viga(101, "V101", 0.0, 2.0) + _viga(901, "VP201", 0.5, 2.5)
    lido = ler_estrib_cobrimentos(texto.replace("\n", "\r\n").encode("cp1252"))
    assert lido == {"V101": CobrimentoEstrib(101, "V101", 2.0, 0.0), "VP201": CobrimentoEstrib(901, "VP201", 2.5, 0.5)}


def test_viga_fora_do_relger_pelo_estrib(pasta):  # noqa: F811
    """RELGER parcial (só a VX99, que não está no LDF, e a VT2 a 2,5 cm); ESTRIB completo com VT1 2,0 cm e VT2 3,0 cm.
    VT1 = 2,0/100 = 0,020 m (pelo ESTRIB); VT2 = 2,5/100 = 0,025 m (o RELGER, rodada mais recente, vale sobre o
    ESTRIB); VT3 fora dos dois fica None (o do edifício)."""
    vig = pasta / "Cobertura" / "VIGAS"
    vig.mkdir()
    (vig / "RELGER.LST").write_bytes(_relger((99, "VX99", 3.0), (2, "VT2", 2.5)).encode("cp1252"))
    (vig / "ESTRIB.LST").write_bytes((CAB + _viga(1, "VT1", 0.0, 2.0) + _viga(2, "VT2", 0.0, 3.0)).encode("cp1252"))
    e, avisos = importar(ler_pasta(pasta), 30.0, volta={"formato": FORMATO})
    cob = _cobs(e)
    assert cob["VT1"] == pytest.approx(0.020)
    assert cob["VT2"] == pytest.approx(0.025)
    assert all(c is None for n, c in cob.items() if n not in ("VT1", "VT2"))
    assert not any("adicional" in a for a in avisos)


def test_so_estrib_com_cobrimento_superior_adicional(pasta):  # noqa: F811
    """Sem RELGER: VT1 2,0 cm (0,020 m) com 0,5 cm de adicional superior, que o Estructo não tem: aviso."""
    vig = pasta / "Cobertura" / "VIGAS"
    vig.mkdir()
    (vig / "ESTRIB.LST").write_bytes((CAB + _viga(1, "VT1", 0.5, 2.0)).encode("cp1252"))
    e, avisos = importar(ler_pasta(pasta), 30.0, volta={"formato": FORMATO})
    assert _cobs(e)["VT1"] == pytest.approx(0.020)
    assert any("VT1" in a and "adicional de 0.5 cm" in a for a in avisos)


def _volta(**cov):
    return {"formato": FORMATO, "materiais": {"caa": "II"}, "cobrimentos": cov}


def test_sem_listagens_pelo_cobrimento_de_vigas_dos_criterios(pasta):  # noqa: F811
    """Sem RELGER e sem ESTRIB, critérios do TQS com vigas 2,0 cm e pilares 2,5 cm. O Estructo junta viga/pilar num
    cobrimento só, o maior: 2,5 cm = 25 mm (≠ 3,0 da CAA II, tabela 7.2). Cada viga recebe o de vigas: 0,020 m."""
    e, _ = importar(ler_pasta(pasta), 30.0, volta=_volta(beamCover=2.0, columnCover=2.5))
    assert e.cobrimentos_usuario["viga/pilar"] == pytest.approx(25.0)
    assert _cobs(e) and all(c == pytest.approx(0.020) for c in _cobs(e).values())


def test_criterios_iguais_nao_mexem_nas_vigas_e_nao_passam_por_cima_do_estrib(pasta):  # noqa: F811
    """Vigas e pilares 2,0 cm: o do edifício já é 2,0 (20 mm) e as vigas ficam None. Com ESTRIB da VT1 a 2,5 cm e
    critérios 2,0/3,0, a VT1 fica 0,025 m (ESTRIB) e as outras 0,020 m (critérios)."""
    e, _ = importar(ler_pasta(pasta), 30.0, volta=_volta(beamCover=2.0, columnCover=2.0))
    assert e.cobrimentos_usuario["viga/pilar"] == pytest.approx(20.0)
    assert all(c is None for c in _cobs(e).values())
    vig = pasta / "Cobertura" / "VIGAS"
    vig.mkdir()
    (vig / "ESTRIB.LST").write_bytes((CAB + _viga(1, "VT1", 0.0, 2.5)).encode("cp1252"))
    e, _ = importar(ler_pasta(pasta), 30.0, volta=_volta(beamCover=2.0, columnCover=3.0))
    cob = _cobs(e)
    assert cob.pop("VT1") == pytest.approx(0.025)
    assert cob and all(c == pytest.approx(0.020) for c in cob.values())
