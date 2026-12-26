"""PG.14 (29/11/2026, opção do estudo rápido; D-981): 2ª ordem local do pilar circular pelo pilar-padrão com
curvatura aproximada (NBR 6118:2023, 15.8.3.3.2), no lugar do método geral, com o critério
`pilares_circular_segunda_ordem`. Padrão: o método geral (o resultado de hoje).

Oráculo à mão (seção circular D = 40 cm, fck 30, γc 1,4; lance de 4 m, ℓe = 4 m nas duas direções; Nd = 1000 kN):
- i = D/4 = 0,10 m; λ = 4/0,10 = 40;
- M1d,mín = Nd·(0,015 + 0,03·0,40) = 1000·0,027 = 27,0 kN·m (11.3.3.4.3);
- direção x: Mx = 40 kN·m no topo e na base (curvatura simples, αb = 0,60 + 0,40·1 = 1,0, 15.8.2 c);
  λ1 = (25 + 12,5·0,04/0,40)/1,0 = 26,25 → 35 (mínimo); λ = 40 > 35: 2ª ordem obrigatória;
- ν = 1000/(π·0,20²·30 000/1,4) = 0,371; 1/r = 0,005/[0,40·(0,371 + 0,5)] = 0,01435 > 0,005/0,40 = 0,0125 → 0,0125;
- Md,tot,x = 1,0·40 + 1000·4²/10·0,0125 = 40 + 20 = 60 kN·m;
- direção y: My = 0 < M1d,mín: Md,tot,y = 27 + 20 = 47 kN·m (o mínimo como M1d,A, αb = 1).
"""
import math

import pytest

from estructo.pilares.contrato import EsforcoPilar, LancePilar
from estructo.pilares.secao_avulsa import DadosSecaoAvulsa, montar_secao
from estructo.pilares.secoes_lance import INTERMEDIARIA, analisar_lance_pilar_padrao


def _lance(n_barras=8):
    sec = montar_secao(DadosSecaoAvulsa(forma="circular", diametro=0.40, cobrimento=0.03, estribo_mm=5.0,
                                        bitola_mm=16.0, n_barras=n_barras, fck=30.0))
    lance = LancePilar("L1", 4.0, 0.0, 4.0, 4.0, sec)
    es = [EsforcoPilar("P1", "L1", est, cota, "C1", N=1000.0, Mx=40.0) for est, cota in (("base", 0.0),
                                                                                        ("topo", 4.0))]
    return lance, es


def test_curvatura_aproximada_da_secao_circular_a_mao():
    lance, es = _lance()
    secoes, _ = analisar_lance_pilar_padrao(lance, es, 0.0, metodo="curvatura", verificar=False, circular=True)
    inter = [s for s in secoes if s.estacao == INTERMEDIARIA]
    assert inter
    h = 0.40
    assert max(abs(s.mx) for s in inter) == pytest.approx(40.0 + 1000.0 * 16.0 / 10.0 * 0.005 / h, rel=5e-3)  # 60
    assert max(abs(s.my) for s in inter) == pytest.approx(27.0 + 20.0, rel=5e-3)                           # 47
    # sem a opção, a seção circular continua recusada pelo pilar-padrão (fica com o método geral)
    from estructo.pilares.pilar_padrao import ForaDoDominio
    with pytest.raises(ForaDoDominio):
        analisar_lance_pilar_padrao(lance, es, 0.0, metodo="curvatura", verificar=False)


def test_circular_com_a_opcao_dimensiona_pela_curvatura_e_o_padrao_nao_muda():
    """No dimensionamento (`menor_arranjo_poligonal` com o `catalogo_circular`): com a opção, as seções do arranjo
    escolhido são as do pilar-padrão (Md,tot de 60 e 47 kN·m acima, com o mesmo D); sem ela (padrão), as do
    método geral, como hoje. Armadura com número ímpar de barras (sem simetria nos dois eixos): fora do domínio do
    pilar-padrão, o arranjo segue pelo método geral."""
    from estructo.pilares.arranjo_poligonal import catalogo_circular, menor_arranjo_poligonal
    from estructo.pilares.arranjos import BITOLAS_PADRAO
    lance, es = _lance()
    cat = catalogo_circular(0.40, bitolas=BITOLAS_PADRAO, cobrimento=0.03, estribo_mm=5.0)
    pp = {"metodo": "curvatura"}
    com = menor_arranjo_poligonal(lance, es, 0.0, bitolas=BITOLAS_PADRAO, catalogo=cat, circular=True,
                                  pilar_padrao=pp)
    sem = menor_arranjo_poligonal(lance, es, 0.0, bitolas=BITOLAS_PADRAO, catalogo=cat, circular=True)
    por_pp = [v.secao for v in com.resultado.verificadas if v.secao.estacao == INTERMEDIARIA]
    if com.arranjo.n_barras % 2 == 0:
        assert max(abs(s.mx) for s in por_pp) == pytest.approx(60.0, rel=5e-3)
    assert all("15.8.3.3.5" in s.porque for s in por_pp) or com.arranjo.n_barras % 2 == 1
    assert not any("15.8.3.3.5" in v.secao.porque for v in sem.resultado.verificadas)
    assert com.arranjo.area <= sem.arranjo.area * 1.5 and math.isfinite(com.arranjo.area)


def test_opcao_nos_criterios_padrao_metodo_geral():
    from estructo import criterios as cr
    from estructo.modelo import Criterio
    from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios
    d = cr.POR_CHAVE["pilares_circular_segunda_ordem"]
    assert d.padrao == "Método geral" and opcoes_dos_criterios().circular_curvatura is False == OpcoesPilar().circular_curvatura
    o = opcoes_dos_criterios([Criterio("pilares_circular_segunda_ordem", d.opcoes[1], "escritório")])
    assert o.circular_curvatura is True
