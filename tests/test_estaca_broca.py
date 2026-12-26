"""BR.1 (D-1400..1402): estaca broca, o pilar circular marcado `estaca_broca`, detalhado como estaca pelo FundaCalc.

LDF inventado no formato do real (OBRA-3 R02, P904/P905: «C 25» NAS sem AP e com «DFS 100» no topo da fundação, MOR no
térreo sob a viga baldrame). Oráculos à mão:
- comprimento (D-1401): base = cota da planta de baixo − DFS = 0,00 − 1,00 = −1,00 m; fundo da viga = 1,00 − 0,30 =
  0,70 m; L = 0,70 − (−1,00) = 1,70 m;
- armadura mínima da broca ø25 (escavada sem fluido): NBR 6118:2023, 18.4.2.2, seção circular com pelo menos 6 barras;
  18.4.2.1, φl ≥ 10 mm; NBR 6122:2022, tabela 4, As ≥ 0,4 % Ac = 0,004 · π · 25² / 4 = 1,96 cm² < 6 · 0,785 = 4,71 cm²;
  estribo: 18.4.3, φt ≥ máx(5; φl/4) = 5 mm e s ≤ 12 φl = 12 cm (CA-50) → 6 φ10 e φ5 c/12.
"""
import pytest

from estructo import criterios as cr
from estructo.aplicacoes import detalhar as dt
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.fundacoes.estacas import broca
from estructo.modelo import Obra, Projeto
from estructo.tqs import importar_ldf as il
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

FATOR = 9.80665

# topo da fundação (cota 0): P1 retangular nasce; P904/P905 circulares ø25 nascem sem fundação, com a base 1 m abaixo;
# P906 circular ø40 (maior que o critério) não é broca
BAIXO = """GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
 3 200.0, 0.0
 4 300.0, 0.0
 5 0.0, 400.0
  P1 'P1' 1 NAS
  P2 'P2' 2 NAS
  P904 'PB4' 3 NAS
  P905 'PB5' 4 NAS
  P906 'P906' 5 NAS
FIM
DIMENSOES
  P1 R 30.000/30.000 BASE 15.000000,15.000000
  P2 R 30.000/30.000 BASE 15.000000,15.000000
  P904 C 25.000 BASE 0.000000,0.000000 DFS 100.000
  P905 C 25.000 BASE 0.000000,0.000000 DFS 100.000
  P906 C 40.000 BASE 0.000000,0.000000
FIM
"""

# térreo (cota 1,00): baldrame V1 14/30 de P1 a P2 passando sobre as brocas
CIMA = """GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
 3 200.0, 0.0
 4 300.0, 0.0
 5 0.0, 400.0
  V1 EIXO 1P1 3P904 4P905 2P2
  P1 'P1' 1 MOR
  P2 'P2' 2 MOR
  P904 'PB4' 3 MOR
  P905 'PB5' 4 MOR
  P906 'P906' 5 MOR
FIM
DIMENSOES
  V1 S1 14.0/30.0
  P1 R 30.000/30.000 BASE 15.000000,15.000000
  P2 R 30.000/30.000 BASE 15.000000,15.000000
  P904 C 25.000 BASE 0.000000,-0.000000
  P905 C 25.000 BASE 0.000000,-0.000000
  P906 C 40.000 BASE 0.000000,0.000000
FIM
"""


def _importar():
    plantas = [PlantaTQS("00-TOPO-FUND", "Outro", 0.0, 1.0, ler_ldf(BAIXO, FATOR)),
               PlantaTQS("01-TERREO", "Outro", 1.0, 3.0, ler_ldf(CIMA, FATOR))]
    return edificio_de_ldf("BR1", plantas, 25.0)


def _pilar(e, nome):
    return next(p for p in e.pilares if p.nome == nome)


def test_importacao_reconhece_a_broca():
    e, avisos = _importar()
    p904, p905 = _pilar(e, "P904"), _pilar(e, "P905")
    assert p904.estaca_broca and p905.estaca_broca
    assert p904.forma == "Circular" and p904.titulo_tqs == "PB4"
    assert p904.rebaixo_base == pytest.approx(1.0)         # «DFS 100» na planta em que nasce
    assert not _pilar(e, "P1").estaca_broca                # retangular
    assert not _pilar(e, "P906").estaca_broca              # ø40 > 30 (critério)
    assert any("PB4: pilar circular ø25" in a and "estaca broca" in a for a in avisos)


def test_criterio_do_diametro_e_o_da_importacao():
    assert cr.POR_CHAVE["brocas_diametro_maximo"].padrao == pytest.approx(il._DIAMETRO_BROCA)
    assert cr.POR_CHAVE["brocas_tipo"].padrao == broca.TIPO_PADRAO


def test_comprimento_do_fundo_da_viga_a_base():
    e, _ = _importar()
    p904 = _pilar(e, "P904")
    assert [v.nome for v in broca.vigas_apoiadas(e, p904)] == ["V1"]
    L, avisos = broca.comprimento(e, p904)
    assert L == pytest.approx(0.70 - (-1.00)) and not avisos


def test_broca_sem_viga_vai_ate_o_topo_com_aviso():
    e, _ = _importar()
    p904 = _pilar(e, "P904")
    e.pavimentos[1].vigas.clear()
    L, avisos = broca.comprimento(e, p904)
    assert L == pytest.approx(1.00 - (-1.00))
    assert any("sem viga baldrame" in a for a in avisos)


def test_detalhe_das_brocas_iguais_pelo_fundacalc():
    e, _ = _importar()
    projeto = Projeto(obra=Obra("BR1"), edificios=[e])
    docs, avisos = broca.documentos(projeto, e)
    assert not avisos
    assert [d.nome for d in docs] == ["PB4=PB5"]
    doc = docs[0]
    assert (doc.tipo, doc.aplicacao["tipo"]) == ("armadura_fundacao", "broca")
    assert doc.pavimento_id == e.pavimentos[0].id                       # folha de fundações (a planta em que nasce)
    assert doc.aplicacao["comprimento"] == pytest.approx(1.70)
    assert sorted(doc.aplicacao["elementos"]) == sorted([_pilar(e, "P904").id, _pilar(e, "P905").id])
    d = doc.aplicacao["dados"]
    assert (d["n_barras"], d["phi_l"], d["phi_t"], d["s"]) == (6, 10.0, 5.0, 12.0)   # oráculo do cabeçalho
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    assert "PB4=PB5 BROCA ø25 - ESCAVADA" in textos and "2X" in textos
    assert any("DA VIGA" in t for t in textos)
    # Eng. Rodrigo, 09/12/2026: 1:25, sem espaçador plástico e sem as notas (fck, estribos, cobrimento, arranque)
    assert doc.escala == 25 and "(ESCALA 1:25)" in textos
    assert not any("ESPAÇADOR" in t or "ROLETE" in t or "CONCRETO" in t or "COBRIMENTO" in t or "ESTRIBOS" in t
                   or "ARRANQUE 40" in t for t in textos)
    # relação: as duas brocas (6 N2 cada e os estribos)
    rel = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.so_relacao]
    assert sum(f.quantidade for f in rel if f.bitola == 10.0) == 12


def test_broca_fora_da_folha_de_pilares_e_no_detalhar():
    e, _ = _importar()
    feitos, _ = pm._armados(e)
    nomes = {f[0].nome for f in feitos}
    assert "P904" not in nomes and "P905" not in nomes and "P1" in nomes
    assert "brocas" in dt.PADRAO and ("armadura_fundacao", "broca") in dt.DETALHES_DO_TIPO["brocas"]
    projeto = Projeto(obra=Obra("BR1"), edificios=[e])
    docs, _ = dt.gerar(projeto, e, tipos=("brocas",))
    assert [d.nome for d in docs] == ["PB4=PB5"]


def test_broca_vai_depois_dos_outros_detalhes_da_folha():
    from estructo.aplicacoes import trelicada_desenho as td
    e, _ = _importar()
    docs, _ = broca.documentos(Projeto(obra=Obra("BR1"), edificios=[e]), e)
    assert broca.ORDEM_NA_FOLHA == td.ORDEM_NA_FOLHA
    assert docs[0].aplicacao[td.ORDEM_NA_FOLHA] > 99


# --- BR.2: Fundações › Estaca broca no modelador ------------------------------------------------------------------------
def test_inserir_broca_sob_a_viga_baldrame():
    """Clique a 5 cm do eixo da V1 (x = 1,00 m): a broca fica no eixo, nasce no topo da fundação e morre no térreo.
    Oráculo à mão: profundidade 2,00 m do fundo da viga (0,70 m) → ponta em −1,30 m → rebaixo = 1,30 m abaixo da cota
    0,00 da planta de baixo; comprimento (D-1401) = 0,70 − (−1,30) = 2,00 m."""
    from estructo.modelo import comandos_modelador as cmd
    e, _av = _importar()
    baixo, cima = sorted(e.pavimentos, key=lambda p: p.cota)
    dif = cmd.inserir_broca(e, cima.id, (1.0, 0.05), 0.25, 2.0)
    from estructo.modelo.comandos import aplicar
    aplicar(e, dif)
    p = next(x for x in e.pilares if x.id == dif.criados[0].id)
    assert p.estaca_broca and p.forma == "Circular"
    assert (p.x, p.y) == pytest.approx((1.0, 0.0))
    assert (p.nasce_pavimento_id, p.morre_pavimento_id) == (baixo.id, cima.id)
    assert p.lances[0].b == pytest.approx(0.25)
    assert p.rebaixo_base == pytest.approx(1.30)
    assert broca.comprimento(e, p)[0] == pytest.approx(2.00)
    assert p.nome not in {"P1", "P2"} and "estaca broca" in dif.descricao


def test_inserir_broca_recusa_fora_da_viga_e_curta():
    from estructo.modelo import comandos_modelador as cmd
    from estructo.modelo.comandos import ComandoRecusado
    e, _av = _importar()
    cima = max(e.pavimentos, key=lambda p: p.cota)
    with pytest.raises(ComandoRecusado, match="viga baldrame"):
        cmd.inserir_broca(e, cima.id, (1.0, 1.0), 0.25, 2.0)       # 1 m ao lado da V1
    with pytest.raises(ComandoRecusado, match="70 cm"):
        cmd.inserir_broca(e, cima.id, (1.0, 0.0), 0.25, 0.5)       # fundo da viga a 0,70 m da planta de baixo
    baixo = min(e.pavimentos, key=lambda p: p.cota)
    with pytest.raises(ComandoRecusado):
        cmd.inserir_broca(e, baixo.id, (1.0, 0.0), 0.25, 2.0)      # sem viga nem planta abaixo
