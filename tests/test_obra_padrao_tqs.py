"""VI.11 obra-padrão (tools/obra_padrao_tqs.py) e a ida dela ao TQS.

Rodada EST-OBRA-PADRAO (13/12/2026, TQS V26.8.42, critérios de fábrica): o FXEXTME parou na Fundação com as sapatas
S1 (pilar em L) e S5 (pilar em U); sem uma ou outra o lote passou (variantes VF/VG pararam, VD sem as duas passou).
A sapata ia pela caixa do pilar sem o «pilar fictício para cálculo», que o TQS exige para pilar não retangular
(docs.tqs.com.br, id 4008); o bloco já ia com ele desde a PB.8b (B18 da OBRA-1)."""
from estructo.tqs import ida
from tools.obra_padrao_tqs import projeto_padrao


def _fundacoes():
    proj = projeto_padrao()
    e = proj.edificios[0]
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as d:
        dados = ida.gravar(e, Path(d) / "ida.json", proj)
    fund = next(p for p in dados["plantas"] if p["nome"] == "Fundação")
    return {f["nome"]: f for f in fund["fundacoes"]}


def test_sapata_sob_pilar_em_l_ou_u_vai_com_pilar_ficticio():
    f = _fundacoes()
    assert f["S1"]["ficticio_tqs"] == [1, 40.0, 40.0]      # L 40 × 40: a caixa
    assert f["S5"]["ficticio_tqs"] == [1, 60.0, 40.0]      # U 60 × 40
    assert f["S2"]["ficticio_tqs"][0] == 0                  # retangular alinhado: sem fictício, como antes


def test_obra_padrao_cobre_os_casos_tipicos():
    e = projeto_padrao().edificios[0]
    pav = {p.nome: p for p in e.pavimentos}
    tipos = {lj.tipo for p in e.pavimentos for lj in p.lajes}
    assert {"Maciça", "Nervurada", "Treliçada"} <= tipos
    assert any(p.nasce_em == "Viga" for p in e.pilares)                    # transição
    assert {p.forma for p in e.pilares} >= {"Em L", "Em U", "Retangular"}
    assert pav["Piso 2"].escadas and pav["Fundação"].blocos and pav["Fundação"].sapatas
    assert any(v.apoios for v in pav["Tipo"].vigas)                         # viga apoiada em viga
    assert len(e.vento.casos) == 4
