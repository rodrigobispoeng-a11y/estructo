"""C3 (VI.10, 10/12/2026): ligação viga–pilar do pórtico igual à do TQS nas obras reais.

- D-1660: os critérios do modelo que mudam a ligação (LEPMOV, REDMOL, flexibilizar no ESPACIAL/CRITPOR.DAT; REDMOL e
  LEPMOL da grelha no CRITGRE.DAT) vêm da pasta do TQS para a obra importada. A OBRA-2 tem LEPMOV 3 (o padrão é 1,5):
  com 1,5, 105 das 255 barras de ligação do Estructo saíam mais flexíveis que as do .POR do TQS; com o 3 lido, 250
  batem (os números da obra ficam na pasta privada).
- D-1661: a mola é a rigidez do pilar equivalente; o trecho de 0,10 m tem o material da viga, então a inércia leva
  Ecs(pilar)/Ecs(viga). Na OBRA-3 (pilares C30, vigas C40) as 232 ligações do .POR saem com 0,842 da fórmula.

Arquivos de critérios inventados no formato das obras (cp1252, CRLF, valor nas 15 primeiras colunas, descrição depois);
nenhum arquivo do TQS no repositório. Oráculos à mão:
- fórmula da ligação (D-188): I = 0,75·Leqv·Capo³/12·Σ(1/Lᵢ)/REDMOL/1,1, Leqv = mín(LEPMOV·bw; Lapo). No pórtico do
  `_caso` (pilares 0,20 × 0,20, vigas 0,20 × 0,50, um lance de 3,00 m): com LEPMOV 0,5 lido do CRITPOR,
  Leqv = mín(0,5 × 0,20; 0,20) = 0,10 → I = 0,75 × 0,10 × 0,20³/12 × (1/3)/1/1,1 = 1,5152·10⁻⁵ m⁴ (metade do padrão);
- Ecs (NBR 6118:2023 8.2.8, granito αE = 1): Eci = 5600·√fck; αi = 0,8 + 0,2·fck/80. C30: 0,875 × 5600 × 5,47723
  = 26 838,4 MPa; C40: 0,900 × 5600 × 6,32456 = 31 875,8 MPa; Ecs(C30)/Ecs(C40) = 0,84197 (o 0,842 do .POR da OBRA-3).
"""
import math

import pytest

from estructo import criterios as cr
from estructo.analitico import portico
from estructo.modelo import Criterio
from estructo.tqs import edificio_pasta as ep
from estructo.tqs.criterios_pasta import ler_criterios_modelo
from test_grelha_pavimento import _caso

CRITPOR = ("              1     (0) area real das barras (1) area *MULAXI\r\n"
           "    3.00000         Multiplicador da area das barras. def 3\r\n"
           "    1.00000         Engastamento parcial de vigas (1)=engaste\r\n"
           "              1     (0) nao (1) flexibilizar ligacao viga-pilar\r\n"
           "    2.00000         Redutor de mola ligacao viga-pilar\r\n"
           "    3.00000         Multipl largura equiv ligacao viga-pilar\r\n"
           "       0.000000     Desativado\r\n")
CRITGRE = ("    1.00000         Fator de reducao de torcao global\r\n"
           "    4.00000         Fator de reducao de mola\r\n"
           "    1.00000         Redutor de mola Z p/apoios elasticos\r\n"
           "    1.00000         Multiplicador da largura equival de pilares\r\n"
           "       0.000000     Fator de reducao de mola horizontal\r\n")


def _grava(raiz, rel, texto):
    arq = raiz.joinpath(*rel.split("/"))
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_bytes(texto.encode("cp1252"))


def test_le_os_criterios_da_ligacao_pela_descricao(tmp_path):
    _grava(tmp_path, "ESPACIAL/CRITPOR.DAT", CRITPOR)
    _grava(tmp_path, "CRITGRE.DAT", CRITGRE)
    r = ler_criterios_modelo(tmp_path)
    assert r.avisos == []
    assert {k: v for k, (v, _arq) in r.valores.items()} == {
        "portico_flexibilizar_ligacoes": 1.0, "portico_redmol": 2.0, "portico_lepmol": 3.0,
        # «Fator de reducao de mola horizontal» (0) não se confunde com o «Fator de reducao de mola» (4)
        "grelha_redmol": 4.0, "grelha_lepmol": 1.0}
    assert r.valores["portico_lepmol"][1] == "ESPACIAL/CRITPOR.DAT"


def test_sem_arquivos_nada_muda(tmp_path):
    r = ler_criterios_modelo(tmp_path)
    assert r.valores == {} and r.avisos == []


def test_repetido_ou_fora_do_intervalo_fica_o_padrao(tmp_path):
    _grava(tmp_path, "ESPACIAL/CRITPOR.DAT",
           CRITPOR + "    2.50000         Multipl largura equiv ligacao viga-pilar\r\n"
           + "    0.00100         Redutor de mola ligacao viga-pilar\r\n")
    r = ler_criterios_modelo(tmp_path)
    assert "portico_lepmol" not in r.valores and "portico_redmol" not in r.valores
    assert len(r.avisos) == 2 and all("fica o padrão" in a for a in r.avisos)
    _grava(tmp_path, "ESPACIAL/CRITPOR.DAT", "    0.01000         Redutor de mola ligacao viga-pilar\r\n")
    r = ler_criterios_modelo(tmp_path)
    assert r.valores == {} and "fora do intervalo" in r.avisos[0]


def test_lepmov_lido_do_tqs_muda_a_ligacao_do_portico(tmp_path):
    """Do arquivo ao pórtico: LEPMOV 0,5 no CRITPOR → sobrescrita do edifício → Leqv = 0,10 no lugar de 0,20."""
    _grava(tmp_path, "ESPACIAL/CRITPOR.DAT", CRITPOR.replace("    3.00000         Multipl",
                                                             "    0.50000         Multipl").replace(
        "    2.00000         Redutor", "    1.00000         Redutor"))
    lido = ep.EdificioPasta(tmp_path, "teste", "", criterios_modelo=ler_criterios_modelo(tmp_path))
    proj, ed, _cob, _laje = _caso(plastifica=False)
    proj.criterios.append(Criterio("portico_secao_t", 0.0, "edifício", ed.id))
    novos = ep.criterios_do_tqs(lido, ed, "10/12/2026")
    assert all(c.escopo == "edifício" and c.alvo == ed.id and c.autor.startswith("TQS: ") for c in novos)
    proj.criterios.extend(novos)
    assert cr.valor_efetivo("portico_lepmol", proj.criterios, ed.norma, edificio=ed.id).valor == pytest.approx(0.5)
    snap = portico.gerar(proj, ed)
    esperado = 0.75 * 0.10 * 0.20 ** 3 / 12 * (1 / 3.0) / 1.0 / 1.1
    molas = [m for b in snap.barras if b.origem[0].motivo == "trecho_viga" for m in (b.mola_i, b.mola_j)]
    assert len(molas) == 8
    assert all(m.inercia == pytest.approx(esperado, rel=1e-6) for m in molas)


def _ecs(fck):
    """NBR 6118:2023 8.2.8, granito (αE = 1), à mão."""
    return (0.8 + 0.2 * fck / 80.0) * 5600.0 * math.sqrt(fck)


def test_oraculo_da_razao_dos_modulos():
    assert _ecs(30.0) / _ecs(40.0) == pytest.approx(0.84197, abs=1e-5)


@pytest.mark.parametrize("fck_viga, fck_pilar", [(30.0, 30.0), (40.0, 30.0), (30.0, 40.0)])
def test_ligacao_com_o_modulo_do_pilar(fck_viga, fck_pilar):
    """D-1661: a inércia do trecho de 0,10 m leva Ecs(pilar)/Ecs(viga); fck iguais, nada muda."""
    proj, ed, _cob, _laje = _caso(plastifica=False)
    proj.criterios.append(Criterio("portico_secao_t", 0.0, "edifício", ed.id))
    ed.fck, ed.fck_pilares = fck_viga, fck_pilar
    snap = portico.gerar(proj, ed)
    vigas = [b for b in snap.barras if b.origem[0].motivo == "trecho_viga"]
    assert vigas and all(b.material_id == f"C{fck_viga:g}" for b in vigas)
    esperado = 0.75 * 0.20 * 0.20 ** 3 / 12 * (1 / 3.0) / 1.0 / 1.1 * _ecs(fck_pilar) / _ecs(fck_viga)
    for b in vigas:
        for m in (b.mola_i, b.mola_j):
            assert m.inercia == pytest.approx(esperado, rel=1e-6)
