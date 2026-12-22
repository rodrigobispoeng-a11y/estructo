"""D-1602 (10/12/2026, OBRA-7): a sigla do pavimento no código da folha vem da prancha de fôrmas da entrega gravada na
pasta da planta do TQS. Oráculo: os nomes dos arquivos da entrega (101-…-PLA-FOR-TER-R00 → TER; 106/107 TIPO3-A/B →
TIPO3; a locação não conta)."""
from pathlib import Path

from estructo.modelo import Edificio, Pavimento
from estructo.tqs import siglas_pavimentos as sp


def _pasta(tmp_path: Path, nome: str, *arquivos: str) -> Path:
    d = tmp_path / nome
    d.mkdir()
    for a in arquivos:
        (d / a).write_bytes(b"")
    return d


def test_sigla_pelo_nome_da_prancha(tmp_path):
    assert sp.sigla_da_pasta(_pasta(tmp_path, "a", "101-SCO-PB-PLA-FOR-TER-R00.DXF", "FOR0004.DWG")) == "TER"
    assert sp.sigla_da_pasta(_pasta(tmp_path, "b", "106-SCO-PB-PLA-FOR-TIPO3-A-R00.DWG",
                                    "107-SCO-PB-PLA-FOR-TIPO3-B-R00.DXF")) == "TIPO3"
    assert sp.sigla_da_pasta(_pasta(tmp_path, "c", "002-SCO-PB-PLA-FOR-LOC-PIL-R00.DXF")) == ""
    assert sp.sigla_da_pasta(_pasta(tmp_path, "d", "FOR0001.DXF")) == ""


def test_importar_nao_troca_a_sigla_editada(tmp_path):
    a = _pasta(tmp_path, "a", "103-SCO-PB-PLA-FOR-LZR-R00.DXF")
    b = _pasta(tmp_path, "b", "110-SCO-PB-PLA-FOR-TLD-R00.DXF")
    ed = Edificio(nome="t")
    p1, p2 = Pavimento(nome="06-LAZER"), Pavimento(nome="11-TELHADO", sigla="COB")
    ed.pavimentos = [p1, p2]
    avisos = sp.importar_siglas(ed, {p1.id: a, p2.id: b})
    assert (p1.sigla, p2.sigla) == ("LZR", "COB")
    assert avisos and "06-LAZER → LZR" in avisos[0]
