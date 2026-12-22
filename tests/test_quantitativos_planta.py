"""Quantitativos de fôrmas e concreto na planta de fôrmas (pedido do Eng. Rodrigo, 28/11/2026).

Oráculo à mão (sem o código), pavimento Tipo na cota 3,00 com o lance do pilar vindo do térreo (0 a 3,00):
- pilar P1 30 × 30 cm centrado em (0; 0): concreto 0,30·0,30·3,00 = 0,270 m³; fôrma 4·0,30·3,00 = 3,600 m²;
- viga V1 14 × 50 de (0; 0) a (5; 0), topo na cota 3,00 (z 2,50 a 3,00), y de −0,07 a 0,07; o pilar ganha o nó e
  tira x de 0 a 0,15: L = 4,85 m; concreto 0,14·4,85·0,50 = 0,33950 m³; fôrma = fundo 0,14·4,85 = 0,679 m² +
  face interna (a laje encosta) 4,85·(0,50 − 0,12) = 1,843 m² + face externa de borda com h cheio 4,85·0,50 =
  2,425 m² → 4,947 m² (regra do TQS, conferida no EST-TESTE-VALIDACAO em 29/11/2026, D-747; antes a hipótese
  descontava a laje nas duas faces, 4,365 m²);
- laje L1 5 × 4 m, 12 cm (z 2,88 a 3,00), de (0; 0) a (5; 4): perde para a viga x 0,15..5, y 0..0,07
  (4,85·0,07 = 0,3395 m²) e para o pilar x 0..0,15, y 0..0,15 (0,0225 m²): fundo 20 − 0,3395 − 0,0225 = 19,638 m²;
  concreto 19,638·0,12 = 2,35656 m³.
"""
import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el
from estructo.modelo.elementos import Laje, Pilar, Viga, sincronizar_lances
from estructo.desenho import quantitativos_planta as qp


def _edificio():
    terreo = Pavimento("Térreo", 0.0, 3.0, "Térreo")
    tipo = Pavimento("Tipo", 3.0, 3.0, "Tipo")
    e = Edificio("Q", "Residencial", pavimentos=[terreo, tipo, Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    p = Pilar("P1", x=0.0, y=0.0, nasce_pavimento_id=terreo.id, morre_pavimento_id=terreo.id)
    el.converter_pilar_antigo(e, p)
    sincronizar_lances(e, p)
    for lc in p.lances:
        lc.b, lc.h = 0.30, 0.30
    e.pilares.append(p)
    tipo.vigas.append(Viga("V1", b=0.14, h=0.50, dfs=0.0, pontos=[(0.0, 0.0), (5.0, 0.0)]))
    tipo.lajes.append(Laje("L1", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)], espessura=0.12))
    return e, tipo


def test_quantitativos_por_grupo_contra_a_conta_a_mao():
    e, tipo = _edificio()
    q = qp.quantitativos_do_pavimento(e, tipo.id)
    d = {g: (f, c) for g, f, c in q.linhas}
    assert d["Pilares"] == pytest.approx((3.600, 0.270), abs=1e-6)
    assert d["Vigas"] == pytest.approx((4.947, 0.33950), abs=1e-6)
    assert d["Lajes"] == pytest.approx((19.638, 2.35656), abs=1e-6)
    assert q.concreto == pytest.approx(0.270 + 0.33950 + 2.35656, abs=1e-6)
    # área do pavimento (projeção): laje 20,00 + viga fora dela (x 0,15..5, y −0,07..0: 4,85·0,07 = 0,3395) + pilar
    # fora da laje (0,09 − 0,0225 = 0,0675) = 20,407 m²
    assert q.area == pytest.approx(20.407, abs=1e-6)


def test_tabela_ao_lado_da_planta_com_total_das_repeticoes():
    e, tipo = _edificio()
    q = qp.quantitativos_do_pavimento(e, tipo.id)
    q.repeticoes = 6
    tracos = qp.tracos_da_tabela(q, (10.0, 5.0), 50)
    textos = [t.texto for t in tracos if t.tipo == "texto"]
    # modelo do escritório (CONSUMO PREVISTO DE MATERIAIS): grupos em colunas, concreto e fôrmas em linhas
    assert textos[0] == "CONSUMO PREVISTO DE MATERIAIS" and "TIPO (×6)" in textos and "PILARES" in textos
    assert "Volume Concreto (m3)" in textos and "Área de Fôrmas (m2)" in textos and "TOTAL" in textos
    # concreto do pavimento 0,270 + 0,3395 + 2,35656 = 2,96606 → «2,97»; × 6 = 17,79636 → «17,80»
    assert "2,97" in textos and "17,80" in textos
    # 2,5 mm de papel na 1:50 = 0,125 m do modelo; valor centrado na coluna
    t = next(t for t in tracos if t.texto == "0,27")
    assert t.altura == pytest.approx(0.125)
    assert not qp.tabela_ao_lado([], q, 50)


def test_nervurada_com_cubetas_sem_forma_na_regiao_das_cubetas():
    """Informação do Eng. Rodrigo (28/11/2026): na laje com cubeta plástica (PavPlus) o TQS não conta fôrma na região
    das cubetas. Oráculo à mão, laje 5,0 × 4,0 m com 24 cubetas T80 (intereixo 0,80, centros x = 0,5 a 4,5 e
    y = 0,8 a 3,2, `test_enchimentos_3d`): células 0,80 × 0,80 juntas formam x 0,10..4,90 e y 0,40..3,60, área
    4,80 · 3,20 = 15,36 m²; fôrma = só a borda maciça, 20,00 − 15,36 = 4,64 m². Concreto = capa 1,000 + nervuras
    1,648 = 2,648 m³ (os vazios não entram)."""
    from tests.test_enchimentos_3d import _distribuida
    _, ed, pav, laje = _distribuida()
    q = qp.quantitativos_do_pavimento(ed, pav.id)
    d = {g: (f, c) for g, f, c in q.linhas}
    assert d["Lajes"] == pytest.approx((4.64, 2.648), abs=1e-6)


def test_consumo_do_edificio_com_repeticoes_e_aco_dos_detalhes(monkeypatch):
    """Resumo estrutural (pedido de 28/11/2026): concreto, fôrmas e aço por pavimento e grupo. Oráculo: o Tipo com 3
    repetições triplica 2,96606 m³ → 8,89818 m³ e a área 20,407 → 61,221 m²; aço: detalhe de viga do Tipo com 100 kg
    (× 3 repetições = 300 kg), detalhe de pilar sem pavimento com 50 kg × multiplicador já embutido (prumada).
    Taxas: 300 kg / 0,33950·3 m³ de vigas = 294,55 kg/m³."""
    from types import SimpleNamespace as NS

    from estructo import consumo as co
    e, tipo = _edificio()
    tipo.repeticoes = 3
    e.documentos = [NS(tipo="armadura_viga", pavimento_id=tipo.id), NS(tipo="armadura_pilar", pavimento_id=""),
                    NS(tipo="desenho_livre", pavimento_id=tipo.id)]
    monkeypatch.setattr(co, "_peso_do_documento", lambda d: {"armadura_viga": 100.0, "armadura_pilar": 50.0}[d.tipo])
    c = co.consumo_do_edificio(e)
    t = next(p for p in c.pavimentos if p.nome == "Tipo")
    assert t.concreto_total == pytest.approx(8.89818, abs=1e-6) and t.area == pytest.approx(61.221, abs=1e-6)
    assert t.aco == {"Vigas": pytest.approx(300.0)} and c.aco_prumadas == pytest.approx(50.0)
    assert c.aco_por_grupo == {"Vigas": pytest.approx(300.0), "Pilares": pytest.approx(50.0)}
    assert c.aco_por_grupo["Vigas"] / c.concreto_por_grupo()["Vigas"] == pytest.approx(294.551, abs=1e-3)


def test_resumo_estrutural_mostra_os_graficos_de_consumo():
    from estructo import relatorios_resultados as rr
    e, tipo = _edificio()
    html = rr._consumo_html(e)
    assert "Consumo de materiais" in html and "pilha:300/" in html and "Espessura média (cm)" in html
    assert "Sem detalhes de armadura" in html


def test_sapata_forma_so_no_rodape_como_o_tqs_e_tabela_da_locacao():
    """EO.1/OBRA-3 R02 (08/12/2026): a «Área de Formas» do TQS Fundações (DIMSAP.LST) é o perímetro × h0 (rodapé):
    S1 80 × 80 cm, altura 40, h0 30 → 4 · 0,80 · 0,30 = 0,96 m² (a parte inclinada não leva fôrma). Na planta de
    locação a tabela diz «FUNDAÇÃO» e a coluna «SAPATAS» (entrega 002)."""
    from estructo.modelo.emissao import TIPO_FUNDACAO
    fund = Pavimento("00-TOPO-FUND", 0.0, 3.0, "Fundação")
    fund.tipo = TIPO_FUNDACAO
    e = Edificio("Q", "Residencial", pavimentos=[fund, Pavimento("Térreo", 3.0, 3.0, "Térreo")])
    fund.sapatas.append(el.Sapata("S1", origem=(0.0, 0.0), altura=0.40, altura_borda=0.30,
                                  contorno=[(-0.4, -0.4), (0.4, -0.4), (0.4, 0.4), (-0.4, 0.4)]))
    q = qp.quantitativos_do_pavimento(e, fund.id)
    d = {g: (f, c) for g, f, c in q.linhas}
    assert d["Fundações"][0] == pytest.approx(0.96, abs=1e-9)
    textos = [t.texto for t in qp.tracos_da_tabela(q, (0.0, 0.0), 50) if t.tipo == "texto"]
    assert "FUNDAÇÃO" in textos and "SAPATAS" in textos and "FUNDAÇÕES" not in textos
    assert "0,96" in textos


def test_pilar_conta_so_o_pe_direito_como_o_tqs():
    """OBRA-3 R02 (09/12/2026, folha 010): no 01-TERREO.LST do TQS o P1 19/30 tem 0,98 m² de fôrma e 0,06 m³ (pé-direito
    de 1,00 m, da Fundação a +9,50 ao Térreo a +10,50), embora o pilar nasça 0,40 m abaixo, no topo da sapata; o total
    dos pilares do Térreo é 30,96 m² e 1,76 m³ (D-1334). Oráculo à mão: pilar 30 × 30 de −0,40 a 3,00 na planta da
    cota 3,00, com a de baixo na cota 0: concreto 0,30·0,30·3,00 = 0,270 m³ e fôrma 4·0,30·3,00 = 3,600 m² (o trecho
    de −0,40 a 0 fica fora); na planta mais baixa, nada muda."""
    from estructo.geometria.solidos import Prisma
    e, tipo = _edificio()
    terreo = e.pavimentos[0]
    quad = ((-0.15, -0.15), (0.15, -0.15), (0.15, 0.15), (-0.15, 0.15))
    pilar = Prisma("P1:t:1", "P1", "Pilar", tipo.id, 1, quad, z0=-0.40, z1=3.0)
    (p,) = qp._no_pe_direito(e, tipo, [pilar])
    assert p.volume == pytest.approx(0.270, abs=1e-9)
    assert qp._forma_da_peca(e, p, [], {}) == pytest.approx(3.600, abs=1e-9)
    assert qp._no_pe_direito(e, terreo, [pilar]) == [pilar]


def test_tabela_da_planta_de_formas_diz_pavimento_e_o_nome_curto():
    """OBRA-3 R02 folha 010 (09/12/2026): a entrega 009 escreve «PAVIMENTO TÉRREO» na primeira célula da tabela."""
    e, tipo = _edificio()
    terreo = e.pavimentos[0]
    terreo.nome = "01-TERREO"
    q = qp.com_nome_da_entrega(e, terreo.id, qp.quantitativos_do_pavimento(e, terreo.id))
    textos = [t.texto for t in qp.tracos_da_tabela(q, (0.0, 0.0), 50) if t.tipo == "texto"]
    assert "PAVIMENTO TÉRREO" in textos and "01-TERREO" not in textos


def test_rotulo_longo_da_tabela_cabe_na_primeira_coluna():
    """OBRA-3 R02 folha 023 (10/12/2026): «PAVIMENTO COBERTURA» na altura do cabeçalho (2,8 mm) passava dos 48 mm da
    primeira coluna e saía da tabela para a esquerda; o texto ficava na planta ao separar a tabela, a planta crescia
    3,4 m para a direita e a folha caía de 1:50 para 1:75. A coluna cresce pela altura em que o rótulo é escrito."""
    from estructo.desenho.fonte_romans import largura_do_texto
    e, tipo = _edificio()
    q = qp.quantitativos_do_pavimento(e, tipo.id)
    q.pavimento = "Pavimento Cobertura"
    k = 50 / 1000.0
    tracos = qp.tracos_da_tabela(q, (0.0, 0.0), 50)
    rotulo = next(t for t in tracos if t.tipo == "texto" and t.texto == "PAVIMENTO COBERTURA")
    x_texto = rotulo.pontos[0][0][0]
    largura = largura_do_texto("PAVIMENTO COBERTURA", rotulo.altura)
    caixa = [x for t in tracos if t.tipo != "texto" for anel in t.pontos for (x, _y) in anel]
    assert x_texto >= min(caixa) + 1e-9
    # o texto fica dentro da primeira coluna (até a primeira linha vertical depois da borda esquerda)
    verticais = sorted({p[0][0] for t in tracos if t.tipo != "texto" for p in t.pontos
                        if len(p) == 2 and abs(p[0][0] - p[1][0]) < 1e-12})
    assert x_texto + largura <= verticais[0] + 1e-9
    assert largura_do_texto("PAVIMENTO COBERTURA", qp.CABECALHO_MM) > qp.COLUNA_ROTULO_MM - 4.0   # o caso que falhava
    assert rotulo.altura == pytest.approx(qp.CABECALHO_MM * k)


def test_trelicada_sem_forma_de_fundo_como_o_tqs():
    """D-2370 (pedido do Eng. Rodrigo, 19/12/2026: «em lajes treliçadas o consumo de fôrmas é menor por conta do EPS e
    vigotas»): a treliçada não leva fôrma de fundo; o TQS lista «H» com fôrma 0,00 em todas as treliçadas
    (02-SUPERIOR.LST da OBRA-14 e da OBRA-3 R02). Mesmo pavimento do oráculo do cabeçalho com a L1 treliçada: a fôrma
    das lajes cai de 19,638 para 0; o concreto e a viga (4,947 m²) não mudam."""
    e, tipo = _edificio()
    tipo.lajes[0].tipo = "Treliçada"
    d = {g: (f, c) for g, f, c in qp.quantitativos_do_pavimento(e, tipo.id).linhas}
    assert d["Lajes"] == pytest.approx((0.0, 2.35656), abs=1e-6)
    assert d["Vigas"] == pytest.approx((4.947, 0.33950), abs=1e-6)


def test_viga_desconta_a_espessura_inteira_da_laje_com_enchimento():
    """D-2370: na laje com enchimento o sólido que encosta na viga é só a capa (5 cm), mas a face da viga fica coberta na
    altura inteira da laje; o TQS desconta a espessura total (V102 do 02-SUPERIOR da OBRA-14: lateral L·(2h − 2·0,16)).
    Oráculo à mão: laje 5,0 × 4,0 m com 24 cubetas (capa 5 + 20 = 25 cm, `test_enchimentos_3d`) e a viga V1 14 × 50
    de (0; 0) a (5; 0), sem pilares: L = 5,00 m; fundo 0,14·5,00 = 0,700 m²; face interna 5,00·(0,50 − 0,25) =
    1,250 m²; face externa de borda 5,00·0,50 = 2,500 m² → 4,450 m² (só a capa daria 5,00·0,45 = 2,25, total 5,450)."""
    _, ed, pav, _laje = _distribuida_com_viga()
    d = {g: (f, c) for g, f, c in qp.quantitativos_do_pavimento(ed, pav.id).linhas}
    assert d["Vigas"][0] == pytest.approx(4.450, abs=1e-6)


def _distribuida_com_viga():
    from tests.test_enchimentos_3d import _distribuida
    hist, ed, pav, laje = _distribuida()
    pav.vigas.append(Viga("V1", b=0.14, h=0.50, dfs=0.0, pontos=[(0.0, 0.0), (5.0, 0.0)]))
    return hist, ed, pav, laje
