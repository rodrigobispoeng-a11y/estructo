"""VI.11c (D-2235, D-2236, 14/12/2026): combinações ELU do pórtico como as do TQS.

Oráculo: o PORFOR.LST da obra-padrão no TQS V26 (critérios de fábrica), «Combinações de carregamentos», com um vento
só (VENT1), coeficientes relativos ao γf = 1,4 do caso (CARRPOR.DAT: GamaF desfavorável 1,4, «considerar GamaF
favorável» 0 em PP e PERM; ACID com ψ0 0,8, ψ1 0,7, ψ2 0,6):
  1 PP+PERM · 2 PP+PERM+ACID · 3 PP+PERM+ACID+0.6VENT1 · 7 PP+PERM+0.8ACID+VENT1
Em fatores absolutos (× 1,4): G 1,4; Q 1,4 ou 0,8·1,4 = 1,12; W 1,4 ou 0,6·1,4 = 0,84. Nenhuma com o γg favorável e
nenhuma «PP+PERM+VENT» sem a acidental.
"""
from __future__ import annotations

import pytest

from estructo.fundacoes.blocos import cargas as cb
from estructo.tqs import carrpor

G, Q, W = "PERM", "ACID", "VENT1"


def _elu(variaveis_sempre: bool, gama_fav: float):
    casos = [cb.CasoCarga(G, cb.PERMANENTE), cb.CasoCarga(Q, cb.VARIAVEL, psi=(0.8, 0.7, 0.6)),
             cb.CasoCarga(W, cb.VENTO, psi=(0.6, 0.3, 0.0))]
    combs, _ = cb.gerar(casos, cb.Coeficientes(1.4, gama_fav, 1.4), finalidades=(cb.ELU,), com_peso_proprio=False,
                        variaveis_sempre=variaveis_sempre)
    return {tuple(sorted((p.caso, round(p.fator, 6)) for p in c.parcelas)) for c in combs}


def test_elu_igual_ao_porfor_do_tqs():
    tqs = {((G, 1.4),), ((Q, 1.4), (G, 1.4)), ((Q, 1.4), (G, 1.4), (W, 0.84)), ((Q, 1.12), (G, 1.4), (W, 1.4))}
    tqs = {tuple(sorted(c)) for c in tqs}
    assert _elu(True, 1.4) == tqs


def test_pela_norma_ficam_as_favoraveis():
    norma = _elu(False, 1.0)
    assert (tuple(sorted(((G, 1.4), (W, 1.4)))) in norma)          # variável favorável fora (NBR 8681 5.1.3.1)
    assert ((G, 1.0),) in norma                                     # permanentes favoráveis


CARRPOR = """-1\t\t\t// Sinalizador de leitura de versão
0\t\t\t// (0)Car (1)Ven (2)Tem (3)Sis (4)Ret (5)Des
0\t\t\t// Versão do caso
PP
PP
Peso Próprio
0\t\t\t// (-1)esp (0)per (1)aci (2)exc (3..)
1.4000\t\t\t// GamaF desfavorável
0\t\t\t// (1) considerar GamaF favorável
1.0000\t\t\t// GamaF favorável
1.0000\t\t\t// Psi0
1.0000\t\t\t// Psi1
1.0000\t\t\t// Psi2
0\t\t\t// (0)Car (1)Ven (2)Tem (3)Sis (4)Ret (5)Des
0\t\t\t// Versão do caso
ACID
ACID
Cargas acidentais
1\t\t\t// (-1)esp (0)per (1)aci (2)exc (3..)
1.4000\t\t\t// GamaF desfavorável
0\t\t\t// (1) considerar GamaF favorável
1.0000\t\t\t// GamaF favorável
0.8000\t\t\t// Psi0
0.7000\t\t\t// Psi1
0.6000\t\t\t// Psi2
"""


def test_criterios_do_carrpor(tmp_path):
    (tmp_path / "ESPACIAL").mkdir()
    (tmp_path / "ESPACIAL" / "CARRPOR.DAT").write_bytes(CARRPOR.encode("latin-1"))
    assert carrpor.criterios_do_carrpor(tmp_path) == pytest.approx(
        {"psi0_variavel": 0.8, "psi1_variavel": 0.7, "psi2_variavel": 0.6, "gama_g_favoravel": 1.4})
    (tmp_path / "ESPACIAL" / "CARRPOR.DAT").write_bytes(
        CARRPOR.replace("0\t\t\t// (1) considerar", "1\t\t\t// (1) considerar", 1).encode("latin-1"))
    assert "gama_g_favoravel" not in carrpor.criterios_do_carrpor(tmp_path)
