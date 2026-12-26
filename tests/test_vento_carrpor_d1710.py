"""D-1710: o vento do edifício lido do ESPACIAL/CARRPOR.DAT do TQS (texto), sem a API.

Oráculo independente: a listagem do pórtico da MESMA rodada do TQS (ESPACIAL/PORFOR.LST da OBRA-7, bloco «Casos de
carregamento horizontal») escreve, para os quatro casos: «V0= 35 m/s S1= 1.00 Rug=4 / CL=C S3= 1.00 Ca= 1.34 A= 90.0»,
«... Ca= 1.34 A= 270.0», «... Ca= 1.21 A= .0» e «... Ca= 1.21 A= 180.0». O trecho abaixo é sintético, no formato do
CARRPOR.DAT dessa rodada (um valor por linha, rótulo depois de «//», CRLF, latin-1), sem dados da obra.
"""
import math

import pytest

from estructo.modelo import Edificio
from estructo.tqs.carrpor import ler_vento, vento_do_carrpor

_CASO = ("{ca:.6f}\t\t// Coeficiente de arrasto\r\n{ang:.6f}\t\t// Ângulo (graus)\r\n{definir}\t\t\t// (1)Definir cota\r\n"
         "{cota:.6f}\t\t// Cota de vento\r\n{exc:.6f}\t\t// 13-03-2020 Valor da excentricidade \r\n")


def _carrpor(aplicar=0, exc=0.0, definir=0, cota=0.0, classe=2, rug=4):
    cab = ("1\t\t\t// (0)Car (1)Ven (2)Tem (3)Sis (4)Ret (5)Des\r\n0\t\t\t// Versão do caso\r\nVENT\r\nVENT\r\nVento\r\n"
           "1\t\t\t// (-1)esp (0)per (1)aci (2)exc (3..)\r\n0\t\t\t// (0)por (1)por+for (2)por+gre (3)gre\r\n"
           "4\t\t\t// Número de casos\r\n0\t\t\t// (1) se caso adicional\r\n0\t\t\t// (1) se VT normal\r\n"
           "0\t\t\t// (1) se carga acidental reduzida\r\n1\t\t\t// Versão do caso vento\r\n35.000000\t\t// V0\r\n"
           f"1.000000\t\t// S1\r\n{rug}\t\t\t// Rugosidade\r\n1.000000\t\t// S3\r\n{classe}\t\t\t// Classe\r\n")
    casos = "".join(_CASO.format(ca=ca, ang=a, definir=definir, cota=cota, exc=exc)
                    for ca, a in ((1.34, 90.0), (1.34, 270.0), (1.21, 0.0), (1.21, 180.0)))
    fim = (f"{aplicar}\t\t\t// 13-03-2020 (1) Aplicar excentricidade\r\n"
           "3\t\t\t// (0)Car (1)Ven (2)Tem (3)Sis (4)Ret (5)Des\r\n0\t\t\t// Versão do caso\r\nSISM\r\n")
    return (cab + casos + fim).encode("latin-1")


def test_le_os_quatro_casos_como_o_porfor():
    v = ler_vento(_carrpor())
    assert (v["v0"], v["s1"], v["s3"], v["categoria"], v["classe"]) == (35.0, 1.0, 1.0, "IV", "C")
    assert [(c["angulo"], c["ca"]) for c in v["casos"]] == [(90.0, 1.34), (270.0, 1.34), (0.0, 1.21), (180.0, 1.21)]
    assert all(c["cota_inicial"] is None and c["excentricidades"] == [] for c in v["casos"])


def test_classe_e_rugosidade():
    assert ler_vento(_carrpor(classe=0, rug=2))["classe"] == "A"
    assert ler_vento(_carrpor(classe=0, rug=2))["categoria"] == "II"
    assert ler_vento(_carrpor(classe=1))["classe"] == "B"


def test_excentricidade_so_com_aplicar():
    assert all(c["excentricidades"] == [] for c in ler_vento(_carrpor(aplicar=0, exc=7.5))["casos"])
    v = ler_vento(_carrpor(aplicar=1, exc=7.5))
    assert v["casos"][0]["excentricidades"] == [[-1, -1, -1, 7.5], [-1, -1, -1, -7.5]]


def test_cota_so_com_definir():
    assert ler_vento(_carrpor(definir=1, cota=12.5))["casos"][0]["cota_inicial"] == 12.5
    assert ler_vento(_carrpor(definir=0, cota=12.5))["casos"][0]["cota_inicial"] is None


def test_sem_vento_ou_v0_zero():
    assert ler_vento("1\t\t\t// Versão do caso\r\n") is None
    assert ler_vento(_carrpor().replace(b"35.000000\t\t// V0", b"0.000000\t\t// V0")) is None


def test_aplica_no_edificio_sem_excentricidade(tmp_path):
    (tmp_path / "ESPACIAL").mkdir()
    (tmp_path / "ESPACIAL" / "CARRPOR.DAT").write_bytes(_carrpor())
    ed = Edificio(nome="E")
    avisos = vento_do_carrpor(tmp_path, ed)
    v = ed.vento
    assert v.informado and v.v0 == 35.0 and (v.categoria, v.classe) == ("IV", "C")
    assert [round(math.degrees(c.angulo), 6) for c in v.casos] == [90.0, 270.0, 0.0, 180.0]
    assert [c.ca for c in v.casos] == [1.34, 1.34, 1.21, 1.21]
    assert v.excentricidade == 0.0                      # o TQS sem «Aplicar excentricidade»: sem os casos ±e
    assert any("D-1710" in a for a in avisos)


def test_pasta_sem_carrpor_nao_muda_nada(tmp_path):
    ed = Edificio(nome="E")
    assert vento_do_carrpor(tmp_path, ed) == [] and not ed.vento.informado


def _bloco_de_excentricidades(lista):
    """O bloco do fim do CARRPOR.DAT como a V26 grava (EST-OP-OBLIQUA, 26/12/2026), valores sintéticos."""
    texto = f"1\t\t\t// Versão de excentricidade de vento\r\n{len(lista)}\t\t\t// Número de excentricidades\r\n"
    for caso, inicial, final, pct in lista:
        texto += (f"{caso}\t\t\t// Caso de vento associado\r\n{inicial}\t\t\t// Piso inicial (-1) primeiro\r\n"
                  f"{final}\t\t\t// Piso final (-1) último\r\n{pct:.2f}\t\t\t// Percentagem de excentricidade\r\n"
                  "0.00\t\t\t// Largura do piso (m)\r\n0.00\t\t\t// Força de vento (tf)\r\n0.00\t\t\t// S2B\r\n"
                  "0.00\t\t\t// S2Fr\r\n0.00\t\t\t// S2P\r\n0.00\t\t\t// Força de lateral vento (tf)\r\n"
                  "0.00\t\t\t// Momento torsor de vento (tfm)\r\n")
    return (texto + "0\t\t\t// Número de casos de protensão\r\n").encode("latin-1")


def test_excentricidade_lancada_por_caso_d3780(tmp_path):
    """D-3780: a ponte manda dois casos por ângulo, com +15 % e −15 %; o TQS os grava no fim do arquivo e deixa em 0 o campo
    do caso. Oráculo: o PORGAMZ da mesma rodada dá γz diferente nos dois casos de cada ângulo (1,036 e 1,043 a 90°)."""
    (tmp_path / "ESPACIAL").mkdir()
    bloco = _bloco_de_excentricidades([(1, -1, -1, 15.0), (2, -1, -1, -15.0)])
    (tmp_path / "ESPACIAL" / "CARRPOR.DAT").write_bytes(_carrpor() + bloco)
    v = ler_vento(_carrpor() + bloco)
    assert [c["excentricidades"][0][3] if c["excentricidades"] else None for c in v["casos"]] == [15.0, -15.0, None, None]
    assert v["casos"][0]["excentricidades"][0] == [-1, -1, -1, 15.0] + [0.0] * 7
    ed = Edificio(nome="E")
    avisos = vento_do_carrpor(tmp_path, ed)
    assert ed.vento.excentricidade == 15.0 and not any("por piso" in a for a in avisos)


def test_excentricidade_so_em_alguns_pisos_avisa_d3780(tmp_path):
    (tmp_path / "ESPACIAL").mkdir()
    (tmp_path / "ESPACIAL" / "CARRPOR.DAT").write_bytes(_carrpor() + _bloco_de_excentricidades([(1, 2, 4, 7.5)]))
    assert any("por piso" in a for a in vento_do_carrpor(tmp_path, Edificio(nome="E")))


@pytest.mark.parametrize("resto", [b"\r\n", b"TITULO\r\n", b"7\r\n8\r\n"])
def test_lista_de_excentricidades_acaba_no_ultimo_campo_d3780(resto):
    """O que vier depois do último campo (linha vazia, texto ou números de outra versão do TQS) não entra na excentricidade."""
    bloco = _bloco_de_excentricidades([(1, -1, -1, 15.0)])
    bloco = bloco[:bloco.index("0\t\t\t// Número de casos de prot".encode("latin-1"))] + resto
    assert ler_vento(_carrpor() + bloco)["casos"][0]["excentricidades"] == [[-1, -1, -1, 15.0] + [0.0] * 7]


def test_excentricidade_de_caso_inexistente_avisa_d3780(tmp_path):
    (tmp_path / "ESPACIAL").mkdir()
    (tmp_path / "ESPACIAL" / "CARRPOR.DAT").write_bytes(_carrpor() + _bloco_de_excentricidades([(0, -1, -1, 15.0)]))
    assert any("não existe" in a for a in vento_do_carrpor(tmp_path, Edificio(nome="E")))
