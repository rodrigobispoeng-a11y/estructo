"""Exemplo conferido à mão: Ø40 cm, ponta a 5 m, argila arenosa (0–3 m) sobre areia argilosa.

Aoki-Velloso, hélice (F1 = 2, F2 = 4):
  atrito: argila arenosa 0,024·350·N/4 = 2,1·N; areia argilosa 0,03·600·N/4 = 4,5·N
          Σ rl·Δl = 2,1·(4+6+8) + 4,5·(12+15) = 159,3 kPa·m → Rl = π·0,4·159,3 = 200,18 kN
  ponta:  rp = 600·15/2 = 4500 kPa → Rp = 4500·π·0,4²/4 = 565,49 kN
Décourt-Quaresma, hélice (α = 0,30, β = 1,0):
  Np = (12+15+20)/3 = 15,667; Rp = 0,30·400·15,667·0,12566 = 236,25 kN
  Nl = (4+6+8)/3 = 6 → rl = 10·(6/3+1) = 30 kPa → Rl = 30·π·0,4·5 = 188,50 kN
  Padm = mín(424,75/2; 236,25/4 + 188,50/1,3) = mín(212,37; 204,06) = 204,06 kN
"""
# Estructo (Q.9g2): cópia dos testes do FundaCalc, só com os imports trocados; fora test_memorial_capa_sumario_e_fundamentacao, test_memorial_com_grupo, test_memorial_pdf, test_conversao_tf_e_arquivo_antigo, test_memorial_cita_as_edicoes_vigentes_das_normas (memorial, análise de Winkler ou PDF, que não vieram).


import json
import math

import pytest
from types import SimpleNamespace

from estructo.fundacoes.estacas.fundacalc import calculo as calc
from estructo.fundacoes.estacas.fundacalc import parametros as pm

def par_ref(**kw) -> pm.Parametros:
    """Parâmetros das contas conferidas à mão (fórmulas puras dos métodos): os do app, sem a
    regra Rp ≤ Rl da NBR 6122:2022, testada à parte (test_regra_da_ponta_nbr_2022 e
    seguintes)."""
    return pm.Parametros(**{"fator_ponta_nbr": math.inf, **kw})


CAMADAS = [calc.Camada(0, 3, "Argila arenosa"), calc.Camada(3, 10, "Areia argilosa")]
SPT = [calc.LeituraSPT(z, n) for z, n in zip(range(1, 9), (4, 6, 8, 12, 15, 20, 25, 30))]


def test_teixeira_conferido_a_mao():
    """Hélice Ø40 (grupo escavada: β = 4 kPa), ponta a 5 m em areia argilosa (α = 200 kPa):
    Np: leituras entre 5 − 4·0,4 = 3,4 m e 5 + 0,4 = 5,4 m → (12 + 15)/2 = 13,5
    Rp = 200·13,5·0,12566 = 339,29 kN; Nl = (4+6+8+12+15)/5 = 9 → rl = 36 kPa
    Rl = 36·π·0,4·5 = 226,19 kN; R/2 = 282,74; Rp/4 + Rl/1,5 = 84,82 + 150,80 = 235,62 kN"""
    r = resultado()
    tx = r.teixeira
    assert [r.trechos[i].z_inf for i in tx.indices_ponta] == [4, 5]
    assert tx.np == pytest.approx(13.5) and tx.solo_tx == "Areia argilosa"
    assert (tx.alfa, tx.beta, tx.grupo) == (200.0, 4.0, "escavada")
    assert tx.Rp == pytest.approx(339.29, abs=0.01)
    assert tx.nl == pytest.approx(9.0) and tx.Rl == pytest.approx(226.19, abs=0.01)
    assert tx.padm_fs == pytest.approx(282.74, abs=0.01)
    assert tx.padm == pytest.approx(235.62, abs=0.01) and tx.criterio == "Rp/4 + Rl/1,5"
    assert r.padm_geotecnica == pytest.approx(204.06, abs=0.01)     # Décourt continua menor
    # média dos três métodos
    media = resultado(par=par_ref(criterio_final=pm.MEDIA))
    assert media.padm_geotecnica == pytest.approx(
        (media.aoki.padm + media.decourt.padm + media.teixeira.padm) / 3)
    # desligado: volta aos dois métodos
    sem = resultado(par=par_ref(usar_teixeira=False))
    assert sem.teixeira is None and sem.tracao.padm_teixeira is None


def test_teixeira_governa_e_limites():
    # pré-moldada (α de pré-moldada e β = 4; sem FS parcial) em argila siltosa com N baixo
    camadas = [calc.Camada(0, 20, "Argila")]                    # argila → argila siltosa
    spt = [calc.LeituraSPT(z, 3) for z in range(1, 16)]
    r = calc.calcular(calc.Estaca(pm.PM_QUADRADA, 30, 10), camadas, spt, par_ref())
    tx = r.teixeira
    assert (tx.solo_tx, tx.alfa, tx.grupo, tx.padm_tx) == ("Argila siltosa", 110.0,
                                                            "pre_moldada", None)
    assert any("fora da faixa de validade" in a for a in r.avisos)       # N = 3 < 4
    # N acima de 40 é limitado a 40
    spt = [calc.LeituraSPT(z, 60) for z in range(1, 16)]
    r = calc.calcular(calc.Estaca(pm.PM_QUADRADA, 30, 10), camadas, spt, par_ref())
    assert r.teixeira.np == 40 and r.teixeira.nl == 40
    # quando é o menor, governa (e a tração também compõe)
    par = par_ref()
    par.beta_tx["escavada"] = 0.5
    r = resultado(par=par)
    assert "Teixeira" in r.governante
    assert r.tracao.padm == min(r.tracao.padm_aoki, r.tracao.padm_decourt,
                                r.tracao.padm_teixeira)


def test_efeito_de_grupo_conferido_a_mao():
    """Bloco 2×2, s = 1,20 m (3·D):
    θ = arctg(0,4/1,2) = 18,435°; P = 4 pares, N = 4 → η = 1 − 18,435/90 = 0,79517
    eficiência: 0,79517·4·204,06 = 649,05 kN
    bloco: perímetro = 4·1,2 + π·0,4 = 6,0566 m; área = 1,44 + 4,8·0,2 + π·0,2² = 2,5257 m²
      Aoki:    (6,0566·159,3 + 4500·2,5257)/2 = 6165,2 kN
      Décourt: (30·6,0566·5 + 0,30·400·15,667·2,5257)/2 = 2828,4 kN
    governa a eficiência: 649,05/4 = 162,26 kN por estaca"""
    r = resultado(arranjo="4", espacamento=1.2)
    g = r.grupo
    assert g.theta == pytest.approx(18.4349, abs=1e-4)
    assert g.eta == pytest.approx(0.79517, abs=1e-5)
    assert g.perimetro == pytest.approx(6.0566, abs=1e-4)
    assert g.area == pytest.approx(2.5257, abs=1e-4)
    assert g.padm_bloco_aoki == pytest.approx(6165.2, abs=0.1)
    assert g.padm_bloco_decourt == pytest.approx(2828.4, abs=0.1)
    assert g.governa == "eficiência"
    assert r.padm_geotecnica == pytest.approx(162.26, abs=0.01)
    assert r.padm_final == pytest.approx(162.26, abs=0.01)
    assert "efeito de grupo" in r.governante
    isolada = resultado()                          # FS efetivo mantido (2,08 com os FS parciais)
    assert (r.ruptura_geotecnica / r.padm_final
            == pytest.approx(isolada.ruptura_geotecnica / isolada.padm_final))
    assert r.tracao.padm == isolada.tracao.padm                        # tração: isolada


@pytest.mark.parametrize("arranjo, pares", [("2", 1), ("3", 3), ("4", 4), ("5", 4), ("6", 7),
                                            ("7", 12), ("8", 10), ("9", 12)])
def test_pares_vizinhos_e_converse_labarre(arranjo, pares):
    g = resultado(arranjo=arranjo).grupo           # s em branco: 2,5·D (D = 40 cm)
    assert g.n == len(pm.ARRANJOS[arranjo][1]) and g.pares == pares
    assert g.s == pytest.approx(1.0)
    malhas = {"2": (1, 2), "4": (2, 2), "6": (2, 3), "8": (2, 4), "9": (3, 3)}
    if arranjo in malhas:                          # forma original de Converse-Labarre
        m, n = malhas[arranjo]
        eta = 1 - g.theta * ((n - 1) * m + (m - 1) * n) / (90 * m * n)
        assert g.eta == pytest.approx(eta)


def test_ruptura_em_bloco_governa_quando_menor():
    r = resultado()
    avisos = []
    g = calc.efeito_grupo(calc.Estaca(pm.HELICE, 40, 5, arranjo="9", espacamento=1.0),
                          r.geometria, r.aoki, r.decourt, par_ref(), 1e5, 2e5, avisos)
    assert g.governa == "ruptura em bloco" and g.padm_grupo == g.padm_bloco


def test_espacamento_do_grupo():
    with pytest.raises(calc.ErroEntrada, match="espaçamento"):
        resultado(arranjo="2", espacamento=0.4)
    assert any("2,5·D" in a for a in resultado(arranjo="2", espacamento=0.8).avisos)
    # em branco adota 2,5·D, o limite inferior usual: sem aviso de espaçamento pequeno
    padrao = resultado(arranjo="2")
    assert padrao.grupo.s == pytest.approx(2.5 * 0.40)
    assert not any("abaixo do usual" in a for a in padrao.avisos)
    assert resultado(arranjo=pm.ISOLADA).grupo is None


def test_tracao_do_grupo_conferida_a_mao():
    """Bloco 2×2, s = 1,20 m, sem peso próprio (k = 0,70, FS = 2):
    bloco: Aoki 0,7·(6,0566·159,3)/2 = 337,69 kN; Décourt 0,7·(30·6,0566·5)/2 = 317,97 kN
    soma das isoladas: 4·mín(0,7·200,18/2; 0,7·188,50/2) = 4·65,97 = 263,90 kN → governa"""
    r = resultado(arranjo="4", espacamento=1.2)
    g = r.grupo
    assert g.tracao_bloco_aoki == pytest.approx(337.69, abs=0.01)
    assert g.tracao_bloco_decourt == pytest.approx(317.97, abs=0.01)
    assert g.tracao_grupo == pytest.approx(263.90, abs=0.01)
    assert g.governa_tracao == "soma das estacas isoladas" and not r.tracao.grupo
    assert r.tracao.padm == pytest.approx(65.97, abs=0.01)


def test_tracao_do_grupo_governada_pelo_bloco():
    r = resultado(arranjo="9", espacamento=1.0)       # 9 estacas a 2,5·D
    g = r.grupo
    assert g.governa_tracao == "arrancamento do bloco" and r.tracao.grupo
    assert r.tracao.padm == pytest.approx(g.tracao_bloco / 9)
    assert r.tracao.padm < g.tracao_isolada
    # com o peso próprio, o bloco de solo e as estacas entram no arrancamento
    par = par_ref(peso_proprio_tracao=True, gama_solo=18.0)
    g2 = resultado(arranjo="9", espacamento=1.0, par=par).grupo
    w = 18.0 * (g2.area_fuste - 9 * math.pi * 0.2 ** 2) * 5 + 25.0 * 9 * math.pi * 0.2 ** 2 * 5
    assert g2.peso_bloco == pytest.approx(w)
    assert g2.tracao_bloco == pytest.approx(g.tracao_bloco + w)


def test_base_alargada_da_franki():
    """V = 180 L → Db = ∛(6·0,18/π) = 0,7005 m; Ap = π·0,7005²/4 = 0,3854 m²."""
    sem = resultado(tipo=pm.FRANKI)
    com = resultado(tipo=pm.FRANKI, volume_base=180.0)
    assert com.geometria.d_ponta == pytest.approx(0.7005, abs=1e-4)
    assert com.geometria.ap == pytest.approx(0.3854, abs=1e-4)
    razao = com.geometria.ap / sem.geometria.ap
    assert com.aoki.Rp_calculado == pytest.approx(sem.aoki.Rp_calculado * razao)
    assert com.decourt.Rp_calculado == pytest.approx(sem.decourt.Rp_calculado * razao)
    assert com.aoki.Rl == sem.aoki.Rl and com.geometria.ac == sem.geometria.ac   # fuste igual
    assert any("base alargada de 180 L" in a for a in com.avisos)
    assert any("não foi considerada" in a for a in sem.avisos)
    # base menor que o fuste: ignorada; outros tipos: o volume não se aplica
    assert not resultado(tipo=pm.FRANKI, volume_base=10.0).geometria.base_alargada
    assert not resultado(volume_base=180.0).geometria.base_alargada
    # no grupo, a base alargada limita o espaçamento
    with pytest.raises(calc.ErroEntrada, match="base alargada"):
        resultado(tipo=pm.FRANKI, volume_base=180.0, arranjo="2", espacamento=0.7)






def resultado(tipo=pm.HELICE, dim=40, ponta=5.0, par=None, **kw):
    estaca = calc.Estaca(tipo, dim, ponta, **kw)
    return calc.calcular(estaca, CAMADAS, SPT, par or par_ref())


def test_aoki_velloso_helice():
    ao = resultado().aoki
    assert (ao.F1, ao.F2) == (2.0, 4.0)
    assert ao.Rl == pytest.approx(200.18, abs=0.01)
    assert ao.Rp == pytest.approx(565.49, abs=0.01)
    assert ao.padm == pytest.approx((200.18 + 565.49) / 2, abs=0.01)
    assert ao.criterio == "R / FS"


def test_decourt_quaresma_helice():
    r = resultado()
    dq = r.decourt
    assert dq.np == pytest.approx(47 / 3)
    assert dq.nl == pytest.approx(6.0)
    assert dq.Rp == pytest.approx(236.25, abs=0.01)
    assert dq.Rl == pytest.approx(188.50, abs=0.01)
    assert dq.padm == pytest.approx(204.06, abs=0.01)
    assert dq.criterio.startswith("Rp/4")
    assert r.padm_final == pytest.approx(204.06, abs=0.01)
    assert r.governante == "Geotécnica — Décourt-Quaresma"


def test_estrutural_helice():
    es = resultado().estrutural
    assert es.padm == pytest.approx(0.85 * 20000 * 0.1256637 / 1.8 / 1.4, rel=1e-6)
    assert not es.precisa_armar


def test_regra_da_ponta_nbr_2022():
    """NBR 6122:2022, 8.2.1.2, no exemplo conferido à mão (hélice Ø40, ponta a 5 m), sem o
    critério adicional: Rp ≤ Rl e Padm = (Rp + Rl)/2.
      Aoki: Rp = 565,49 > Rl = 200,18 → Rp = 200,18; Padm = 200,18 kN
      Décourt: Rp = 236,25 > Rl = 188,50 → Rp = 188,50; Padm = mín(377,00/2;
               188,50/4 + 188,50/1,3) = mín(188,50; 192,12) = 188,50 kN
      Teixeira: Rp = 339,29 > Rl = 226,19 → Rp = 226,19; Padm = mín(226,19;
               226,19/4 + 226,19/1,5) = mín(226,19; 207,35) = 207,35 kN
      → Padm geotécnica = 188,50 kN (antes da regra: 204,06 kN)"""
    r = resultado(par=pm.Parametros())
    assert r.aoki.Rp == pytest.approx(200.18, abs=0.01) == r.aoki.Rl
    assert r.aoki.padm == pytest.approx(200.18, abs=0.01)
    assert r.decourt.Rp == pytest.approx(188.50, abs=0.01)
    assert r.decourt.padm == pytest.approx(188.50, abs=0.01)
    assert r.teixeira.padm == pytest.approx(207.35, abs=0.01)
    assert r.padm_geotecnica == pytest.approx(188.50, abs=0.01)
    assert all("NBR 6122:2022" in m.limite_rp for m in calc.metodos_de(r).values())
    assert any("Rp ≤ 1·Rl (NBR 6122:2022" in a or "Rp ≤ 1·Rl" in a for a in r.avisos)
    # sem limite fora da norma: na raiz, a ponta entra com o valor calculado
    raiz = resultado(pm.RAIZ, par=pm.Parametros())
    assert all(m.Rp == pytest.approx(m.Rp_calculado) for m in calc.metodos_de(raiz).values())
    assert not hasattr(pm.Parametros(), "limite_rp_rl")


def test_contato_da_ponta_nao_garantido():
    """Sem contato efetivo da ponta garantido: Rp = 0 e Padm = Rl/2 (NBR 6122:2022)."""
    r = resultado(par=pm.Parametros(contato_ponta=False))
    for m in calc.metodos_de(r).values():
        assert m.Rp == 0 and m.rp == 0
    assert r.aoki.padm == pytest.approx(r.aoki.Rl / 2)
    assert r.padm_geotecnica == pytest.approx(min(m.Rl / 2 for m in calc.metodos_de(r).values()))
    assert any("não garantido" in a for a in r.avisos)
    # não vale para os tipos fora da regra (raiz, por exemplo)
    raiz = resultado(pm.RAIZ, par=pm.Parametros(contato_ponta=False))
    assert raiz.aoki.Rp > 0


def test_escavadas_sem_ponta_por_padrao():
    """Escavadas com e sem fluido: por padrão a ponta não é considerada (Rp = 0, Padm = Rl/2);
    a hélice e os demais tipos não mudam. Projetos gravados antes da opção mantêm a ponta."""
    for tipo in pm.ESCAVADAS:
        r = resultado(tipo, par=pm.Parametros())
        for m in calc.metodos_de(r).values():
            assert m.Rp == 0 and m.rp == 0
        assert r.aoki.padm == pytest.approx(r.aoki.Rl / 2)
        assert r.aoki.limite_rp.startswith("Rp = 0: ponta não considerada")
        assert any("resistência de ponta não considerada" in a for a in r.avisos)
        assert resultado(tipo, par=pm.Parametros(ponta_escavadas=True)).aoki.Rp > 0
    # mesmo com o Anexo J marcado, a ponta só entra com a opção das escavadas
    assert resultado(pm.ESC_FLUIDO, par=pm.Parametros(anexo_j_fluido=True)).aoki.Rp == 0
    assert resultado(par=pm.Parametros()).aoki.Rp > 0
    assert resultado(pm.STRAUSS, par=pm.Parametros()).aoki.Rp > 0
    assert not pm.Parametros.de_dict(None).ponta_escavadas
    assert pm.Parametros.de_dict({"fs_global": 2.0, "ponta_escavadas": False}) \
        .ponta_escavadas is False
    assert pm.Parametros.de_dict({"fs_global": 2.0, "contato_ponta": True}).ponta_escavadas


def test_escavada_regra_da_ponta_estendida():
    """Escavada sem fluido: a regra da NBR (Rp ≤ Rl) vale por extensão (marcada nos
    Parâmetros); desmarcada, a ponta entra com o valor calculado."""
    ao = resultado(pm.ESC_SECO, par=pm.Parametros(ponta_escavadas=True)).aoki
    assert ao.Rl == pytest.approx(200.18 * 4 / 6, abs=0.01)
    assert ao.Rp == pytest.approx(ao.Rl) and ao.padm == pytest.approx(ao.Rl)
    par = pm.Parametros(ponta_escavadas=True)
    par.tipos[pm.ESC_SECO]["limite_ponta"] = False
    assert resultado(pm.ESC_SECO, par=par).aoki.Rp == pytest.approx(
        600 * 15 / 3 * math.pi * 0.4 ** 2 / 4)
    # na hélice e na escavada com fluido, a regra é obrigatória (a marcação não a desliga)
    par.tipos[pm.HELICE]["limite_ponta"] = False
    assert resultado(par=par).aoki.Rp == pytest.approx(resultado(par=par).aoki.Rl)


def test_ponta_entre_leituras_usa_o_menor_n():
    """Ponta a 4,5 m: entre as leituras de 4 m (N = 12) e 5 m (N = 15) → N da ponta = 12
    (a leitura de 5 m foi feita abaixo da ponta)."""
    r = resultado(ponta=4.5)
    assert r.aoki.np == 12
    assert r.decourt.valores_ponta == [12, 12, 20]        # trecho acima, ponta, trecho abaixo
    assert resultado(ponta=5.0).aoki.np == 15


def test_pre_moldada_f1_automatico():
    r = resultado(pm.PM_QUADRADA, dim=25)
    assert r.aoki.F1 == pytest.approx(1.3125)
    assert r.aoki.F2 == pytest.approx(2.625)
    assert r.geometria.ap == pytest.approx(0.0625)
    assert r.geometria.u == pytest.approx(1.0)


def test_pre_moldada_circular_vazada_e_fabricante():
    r = resultado(pm.PM_CIRCULAR, dim=40, d_interno_cm=20, carga_fabricante=300.0)
    assert r.geometria.ac == pytest.approx(r.geometria.ap * 0.75)
    assert r.estrutural.padm == 300.0 and r.estrutural.fabricante


def test_ponta_parcial_e_topo_rebaixado():
    ao = resultado(ponta=4.5, topo=0.5).aoki
    soma = 2.1 * (4 * 0.5 + 6 + 8) + 4.5 * 12 + 4.5 * 15 * 0.5
    assert ao.Rl == pytest.approx(3.14159265 * 0.4 * soma, rel=1e-6)
    assert ao.np == 12              # ponta entre as leituras de 4 m (12) e 5 m (15): a menor


def test_carga_de_projeto():
    r = resultado(carga_projeto=250.0)
    assert r.taxa == pytest.approx(250 / 204.06, rel=1e-4)
    assert r.atende is False


def test_erros_de_entrada():
    with pytest.raises(calc.ErroEntrada):
        resultado(ponta=9.0)
    with pytest.raises(calc.ErroEntrada):
        calc.calcular(calc.Estaca(pm.HELICE, 40, 5), [calc.Camada(1, 9, "Areia")], SPT,
                      par_ref())


def test_ultima_camada_estendida_ate_o_fim_da_sondagem():
    r = calc.calcular(calc.Estaca(pm.HELICE, 40, 5.0), [calc.Camada(0, 3, "Argila arenosa"),
                                                        calc.Camada(3, 4.5, "Areia argilosa")],
                      SPT, par_ref())
    assert r.decourt.Rl == pytest.approx(188.50, abs=0.01)
    assert {t.solo for t in r.trechos if t.z_sup >= 4.5} == {"Areia argilosa"}
    assert any("estendida até o fim da sondagem" in a for a in r.avisos)


def test_sem_spt_abaixo_da_ponta_gera_aviso():
    r = resultado(ponta=8.0)
    assert r.decourt.np == pytest.approx((25 + 30) / 2)
    assert any("abaixo da ponta" in a for a in r.avisos)


def test_geometria_minima_por_tipo():
    # escavadas: Ø ≥ 20 cm
    for tipo in (pm.ESC_SECO, pm.ESC_FLUIDO):
        with pytest.raises(calc.ErroEntrada, match="dimensão mínima é 20 cm"):
            resultado(tipo=tipo, dim=15)
        assert resultado(tipo=tipo, dim=20).padm_final > 0
    # Ø ≥ 20 cm em todas, exceto as pré-moldadas
    for tipo in (pm.HELICE, pm.RAIZ, pm.STRAUSS, pm.FRANKI):
        with pytest.raises(calc.ErroEntrada, match="dimensão mínima é 20 cm"):
            resultado(tipo=tipo, dim=15)
    assert resultado(tipo=pm.PM_QUADRADA, dim=15).padm_final > 0
    # comprimento: 2 m na escavada sem fluido, 4 m nas demais
    assert resultado(tipo=pm.ESC_SECO, ponta=2.0).padm_final > 0
    with pytest.raises(calc.ErroEntrada, match="comprimento mínimo é 2 m"):
        resultado(tipo=pm.ESC_SECO, ponta=1.5)
    for tipo in (pm.HELICE, pm.ESC_FLUIDO, pm.STRAUSS, pm.FRANKI, pm.RAIZ, pm.PM_QUADRADA):
        with pytest.raises(calc.ErroEntrada, match="comprimento mínimo é 4 m"):
            resultado(tipo=tipo, ponta=3.5)
    with pytest.raises(calc.ErroEntrada, match="L = ponta − topo = 3,5 m"):
        resultado(ponta=5.0, topo=1.5)                                   # conta a partir do topo
    # editável nos Parâmetros
    par = par_ref()
    par.tipos[pm.HELICE]["comp_min_m"] = 3.0
    assert resultado(ponta=3.5, par=par).padm_final > 0


def test_curva_e_parametros_json():
    pontos = calc.curva_profundidade(calc.Estaca(pm.HELICE, 40, 5), CAMADAS, SPT,
                                     par_ref())
    assert [p.ponta for p in pontos] == list(range(1, 6))    # do topo à ponta, L < 4 m inclusive
    pontos = calc.curva_profundidade(calc.Estaca(pm.HELICE, 40, 5.5, topo=1.5), CAMADAS, SPT,
                                     par_ref())
    assert [p.ponta for p in pontos] == [3, 4, 5, 5.5]       # ≥ 1 m de fuste; a ponta adotada
    par = par_ref()
    par.solos["Areia"]["K"] = 0.9
    par.fs_global = 2.5
    lido = pm.Parametros.de_dict(json.loads(json.dumps(par.para_dict())))
    assert lido == par




def test_sem_atrito_no_primeiro_metro():
    par = par_ref(comprimento_sem_atrito=1.0)
    r = resultado(par=par)
    assert r.aoki.Rl == pytest.approx(3.14159265 * 0.4 * (2.1 * (6 + 8) + 4.5 * (12 + 15)),
                                      rel=1e-6)
    assert r.decourt.L == pytest.approx(4.0)
    assert r.decourt.nl == pytest.approx(7.0)
    assert r.decourt.Rl == pytest.approx(10 * (7 / 3 + 1) * 3.14159265 * 0.4 * 4, rel=1e-6)
    with pytest.raises(calc.ErroEntrada):
        resultado(par=par_ref(comprimento_sem_atrito=5.0))




def test_curva_tem_ruptura_e_admissivel():
    r = resultado()
    pontos = calc.curva_profundidade(r.estaca, CAMADAS, SPT, par_ref())
    p5 = next(p for p in pontos if p.ponta == 5)
    assert p5.admissivel == pytest.approx(r.padm_final)
    assert p5.ruptura == pytest.approx(r.decourt.R)



def test_tracao():
    r = resultado()
    tr = r.tracao
    assert tr.padm_aoki == pytest.approx(0.7 * 200.18 / 2, abs=0.01)
    assert tr.padm_decourt == pytest.approx(0.7 * 188.50 / 2, abs=0.01)
    assert tr.padm == pytest.approx(tr.padm_decourt) and tr.criterio == "Décourt-Quaresma"
    com_peso = resultado(par=par_ref(peso_proprio_tracao=True)).tracao
    assert com_peso.peso == pytest.approx(25 * 0.1256637 * 5, rel=1e-6)
    assert com_peso.padm == pytest.approx(tr.padm + com_peso.peso)


def test_strauss_e_franki():
    st = resultado(pm.STRAUSS)
    assert (st.aoki.F1, st.aoki.F2) == (3.0, 6.0)          # como escavada
    assert st.aoki.Rl == pytest.approx(200.18 * 4 / 6, abs=0.01)
    st = resultado(pm.STRAUSS, par=pm.Parametros())
    assert "NBR 6122:2022" in st.decourt.limite_rp          # regra da ponta estendida
    fr = resultado(pm.FRANKI)
    assert fr.decourt.Rp == pytest.approx(400 * 47 / 3 * 0.1256637, rel=1e-5)
    assert fr.decourt.Rl == pytest.approx(188.50, abs=0.01)
    assert fr.estrutural.sigma_lim == 0
    assert any("Franki" in a for a in fr.avisos)


def test_armadura_helice():
    from estructo.fundacoes.estacas.fundacalc import armadura as arm
    r = resultado()
    ra = arm.verificar(r, arm.Armadura(6, 10.0, 5.0, 12.0), par_ref())
    itens = {v.item: v for v in ra.verificacoes}
    assert ra.taxa == pytest.approx(4.712389 / 1256.6371 * 100, rel=1e-6)
    assert not itens["Taxa mínima de armadura"].ok           # 0,375 % < 0,5 %
    assert ra.as_min_6118 == pytest.approx(0.004 * 1256.6371, rel=1e-6)
    assert ra.nd == pytest.approx(1.4 * 204.06, abs=0.02)
    assert ra.comp_min == 4.0 and ra.comp_adotado == 4.0
    assert ra.s_max == pytest.approx(12.0) and itens["Espaçamento dos estribos"].ok
    ok = arm.verificar(r, arm.Armadura(6, 12.5, 5.0, 15.0), par_ref())
    assert ok.ok, [v for v in ok.verificacoes if not v.ok]
    # cobrimento padrão 4,5 cm: círculo das barras Ø 40 − 2·4,5 − 2·0,5 − 1,25 = 28,75 cm
    assert ok.espac_eixo_mm == pytest.approx(287.5 * 0.5, rel=1e-6)
    assert ok.n_estribos == 400 // 15 + 1


def test_armadura_tracao_integral_e_pre_moldada():
    from estructo.fundacoes.estacas.fundacalc import armadura as arm
    r = resultado()
    ra = arm.verificar(r, arm.Armadura(6, 12.5, 5.0, 15.0), par_ref(),
                       arm.Cargas(fz=-50.0))
    assert ra.tracao and ra.nd == pytest.approx(-70.0)
    assert ra.comp_min == pytest.approx(5.0)
    itens = {v.item: v for v in ra.verificacoes}
    assert itens["Tração geotécnica: |Fz| ≤ Padm,t"].ok == (50.0 <= r.tracao.padm)
    assert itens["Flexo-tração oblíqua"].ok  # 70 kN < As·fyd = 320 kN
    assert not arm.verificar(resultado(pm.PM_QUADRADA, dim=25), arm.Armadura(),
                             par_ref()).aplicavel
    assert arm.verificar(resultado(pm.FRANKI), arm.Armadura(), par_ref()).comp_min == 5.0


def test_diagrama_de_interacao_limites():
    from estructo.fundacoes.estacas.fundacalc import armadura as arm
    r = resultado()
    a = arm.Armadura(6, 12.5, 5.0, 15.0)
    ra = arm.verificar(r, a, par_ref())
    as_m2 = a.as_cm2 / 1e4
    # compressão centrada: 0,85·fcd·Ac + As·σs(2 ‰) — a mesma fórmula da capacidade estrutural
    assert ra.nrd_max == pytest.approx(0.85 * 20000 / 1.8 * 0.1256637 + as_m2 * 420000, rel=0.01)
    assert ra.nrd_min == pytest.approx(-as_m2 * 500000 / 1.15, rel=1e-6)
    m = dict(ra.diagrama)
    assert max(ra.diagrama, key=lambda t: t[1])[0] > 0   # máximo de MRd com compressão
    assert ra.diagrama[0][1] == pytest.approx(0, abs=1) and ra.diagrama[-1][1] < 5
    assert ra.mrd > 0 and ra.uso_flexao == 0 and m


def test_flexao_e_cisalhamento():
    from estructo.fundacoes.estacas.fundacalc import armadura as arm
    r = resultado()
    a = arm.Armadura(6, 12.5, 5.0, 15.0)
    ra = arm.verificar(r, a, par_ref(), arm.Cargas(fz=150.0, fx=30.0, fy=40.0))
    assert ra.vd == pytest.approx(1.4 * 50.0)
    # NBR 6122:2022, Tabela 4 (hélice, agressividade I e II): C30 com γc = 2,7
    vc0 = 0.6 * 0.21 * 30 ** (2 / 3) / 2.7 * 1000 * 0.4 * 0.32
    assert ra.vc == pytest.approx(2 * vc0, rel=1e-6)       # Md = 0: Vc = 2·Vc0
    assert ra.vrd2 == pytest.approx(0.27 * 0.88 * 30000 / 2.7 * 0.4 * 0.32, rel=1e-6)
    assert ra.vsw == pytest.approx(2 * 19.635e-6 / 0.15 * 0.9 * 0.32 * 434782.6, rel=1e-4)
    assert ra.avisos
    grande = arm.verificar(r, a, par_ref(), arm.Cargas(fz=150.0, mx=60.0, my=80.0))
    assert grande.md == pytest.approx(140.0)
    assert not {v.item: v for v in grande.verificacoes}["Flexo-compressão oblíqua"].ok
    assert grande.vc < 2 * vc0                               # Vc cai com o momento


def test_vc_na_flexo_compressao_com_m0_caracteristico():
    """NBR 6118:2026, 17.4.2.2 c): Vc = Vc0·(1 + M0/MSd,máx) ≤ 2·Vc0, com M0 = momento que anula
    a compressão na borda, calculado com γf = 1,0 (força normal característica), e MSd,máx = o
    maior momento de cálculo no trecho. Conta à mão (hélice Ø 40, C30, γc = 2,7, γf = 1,4):
    Nk = 150 kN, Mk = 10 kN·m → M0 = Nk·W/A = 150·0,40/8 = 7,5 kN·m; MSd = 14 kN·m;
    Vc = Vc0·(1 + 7,5/14) = 1,5357·Vc0 (com Nd no M0 daria 1,75·Vc0, contra a segurança)."""
    from estructo.fundacoes.estacas.fundacalc import armadura as arm
    r = resultado()
    a = arm.Armadura(6, 12.5, 5.0, 15.0)
    vc0 = 0.6 * 0.21 * 30 ** (2 / 3) / 2.7 * 1000 * 0.4 * 0.32
    ra = arm.verificar(r, a, par_ref(), arm.Cargas(fz=150.0, fx=30.0, fy=40.0, mx=6.0, my=8.0))
    assert ra.md == pytest.approx(14.0)
    assert ra.vc == pytest.approx(vc0 * (1 + 7.5 / 14.0), rel=1e-6)


def test_vc_ao_longo_da_estaca_usa_o_momento_maximo_do_trecho():
    """Com os esforços de Winkler, MSd,máx é o maior Md ao longo da estaca (NBR 6118:2026,
    17.4.2.2: "o de maior valor no semitramo"; tomado na estaca toda, a favor da segurança).
    No topo (Md = 0, V máximo) o Vc não pode subir para 2·Vc0. Conta à mão: Nk = 150 kN no topo
    e 140 kN a 2 m, Mk,máx = 25 kN·m → MSd,máx = 35 kN·m; M0 = Nk·0,40/8."""
    from types import SimpleNamespace as No
    from estructo.fundacoes.estacas.fundacalc import armadura as arm
    r = resultado()
    a = arm.Armadura(6, 12.5, 5.0, 15.0)
    vc0 = 0.6 * 0.21 * 30 ** (2 / 3) / 2.7 * 1000 * 0.4 * 0.32
    nos = [No(s=0.0, z=0.0, n=150.0, m=0.0, v=30.0), No(s=1.0, z=1.0, n=145.0, m=25.0, v=10.0),
           No(s=2.0, z=2.0, n=140.0, m=5.0, v=8.0)]
    ra = arm.verificar(r, a, par_ref(), arm.Cargas(fz=150.0), wk=SimpleNamespace(nos=nos))
    esperado = [vc0 * min(1 + nk * 0.4 / 8 / 35.0, 2) for nk in (150.0, 145.0, 140.0)]
    assert [l["vc"] for l in ra.secoes] == pytest.approx(esperado, rel=1e-6)
    assert ra.secoes[0]["vc"] == pytest.approx(vc0 * (1 + 7.5 / 35.0), rel=1e-6)


def test_cisalhamento_abaixo_da_armadura_como_concreto_simples():
    """Abaixo da armadura a seção é de concreto simples (NBR 6118:2023, 24.5.2.1 e 24.5.2.3):
    τwRd = 0,30·fctd·(1 + 3·σcmd/fck), fator ≤ 2, na flexo-compressão; γc = máx(γc NBR 6122;
    1,68); τwd = (4/3)·Vd/A na seção circular (hipótese elástica). Conta à mão (hélice Ø 40,
    C30, γc = 2,7): fctd = 0,21·30^(2/3)/2,7 = 0,7509 MPa; A = π·0,2² = 0,12566 m²;
    nó a 3 m: Nd = 1,4·140 = 196 kN, σcmd = 1,5597 MPa, fator = 1 + 3·1,5597/30 = 1,1560;
    VRd = 0,30·750,9·1,1560·0,12566·3/4 = 24,54 kN < Vd = 1,4·19 = 26,6 kN."""
    from estructo.fundacoes.estacas.fundacalc import armadura as arm
    r = resultado()
    a = arm.Armadura(6, 12.5, 5.0, 15.0, comprimento_m=1.5)
    nos = [SimpleNamespace(s=0.0, z=0.0, n=150.0, m=0.0, v=30.0),
           SimpleNamespace(s=1.0, z=1.0, n=145.0, m=5.0, v=10.0),
           SimpleNamespace(s=3.0, z=3.0, n=140.0, m=1.0, v=19.0)]
    ra = arm.verificar(r, a, par_ref(), arm.Cargas(fz=150.0), wk=SimpleNamespace(nos=nos))
    ac = math.pi * 0.2 ** 2
    fator = 1 + 3 * (1.4 * 140.0 / ac / 1000) / 30
    vrd_cs = 0.30 * 0.21 * 30 ** (2 / 3) / 2.7 * fator * 1000 * ac * 3 / 4
    assert fator == pytest.approx(1.1560, abs=1e-4) and vrd_cs == pytest.approx(24.54, abs=0.01)
    abaixo = ra.secoes[2]
    assert not abaixo["barras"] and abaixo["vsw"] == 0
    assert abaixo["vc"] == pytest.approx(vrd_cs, rel=1e-6)
    assert abaixo["uso_v"] == pytest.approx(1.4 * 19.0 / vrd_cs, rel=1e-6)
    assert ra.z_critico_v == 3.0
    itens = {v.item: v for v in ra.verificacoes}
    tracao = itens["Cisalhamento: tração diagonal"]
    assert not tracao.ok and "concreto simples" in tracao.calculado
    assert "0,30·fctd" in tracao.limite and "24.5.2.3" in tracao.referencia
    # o comprimento mínimo por tensões passa a cobrir a seção que falha ao cisalhamento
    s_nec, _ = arm.comprimento_por_tensoes(r, SimpleNamespace(nos=nos), par_ref(), 1.4)
    assert s_nec == 3.0


def test_vrd_concreto_simples_limites_da_norma():
    """NBR 6118:2023, 24.5.2.1 e 24.5.2.3: fator (1 + 3·σcmd/fck) ≤ 2; sem ganho na tração;
    γc nunca menor que 1,2·1,4 = 1,68 (C20, A = 0,1 m², γc = 1,4 → usa 1,68)."""
    from estructo.fundacoes.estacas.fundacalc import armadura as arm
    fctd = 0.21 * 20 ** (2 / 3) / 1.68
    base = 0.30 * fctd * 1000 * 0.1 * 3 / 4
    assert arm.vrd_concreto_simples(0.0, 0.1, 20.0, 1.4) == pytest.approx(base, rel=1e-9)
    assert arm.vrd_concreto_simples(-50.0, 0.1, 20.0, 1.4) == pytest.approx(base, rel=1e-9)
    assert arm.vrd_concreto_simples(10000.0, 0.1, 20.0, 1.4) == pytest.approx(2 * base, rel=1e-9)
    # σcmd = 200/0,1 = 2 MPa → fator 1,3
    assert arm.vrd_concreto_simples(200.0, 0.1, 20.0, 1.4) == pytest.approx(1.3 * base, rel=1e-9)


def test_trava_do_nivel_dagua():
    par = par_ref()
    seca = calc.Estaca(pm.ESC_SECO, 40, 5.0)
    assert calc.trava_nivel_agua(seca, None, par) is None             # N.A. não informado
    assert calc.trava_nivel_agua(seca, 5.0, par) is None              # ponta no N.A.
    motivo = calc.trava_nivel_agua(seca, 3.0, par)
    assert "não pode ser executada" in motivo and "3 m" in motivo and "5 m" in motivo
    assert "strauss" not in motivo.split("Escolha")[1].lower()        # não sugere travado
    assert calc.trava_nivel_agua(calc.Estaca(pm.STRAUSS, 40, 5.0), 3.0, par)
    for tipo in (pm.HELICE, pm.ESC_FLUIDO, pm.RAIZ, pm.FRANKI, pm.PM_QUADRADA):
        assert calc.trava_nivel_agua(calc.Estaca(tipo, 40, 5.0), 3.0, par) is None
    par.tipos[pm.ESC_SECO]["abaixo_na"] = True                        # liberado nos Parâmetros
    assert calc.trava_nivel_agua(seca, 3.0, par) is None
    # projetos antigos (sem a chave) recebem o padrão
    assert pm.Parametros.de_dict({"tipos": {pm.HELICE: {"F1": 2.0}}}).tipos[pm.STRAUSS][
        "abaixo_na"] is False


def test_anexo_j_escavada_com_fluido():
    """NBR 6122:2022, 8.2.1.2: na escavada com fluido com os procedimentos especiais do Anexo J
    assegurados, Padm = (Rl + Rp)/2 com Rp = valor calculado (sem Rp ≤ Rl)."""
    base = pm.Parametros(ponta_escavadas=True)
    limitada = resultado(pm.ESC_FLUIDO, par=base)
    assert limitada.aoki.Rp == pytest.approx(limitada.aoki.Rl)        # Rp ≤ Rl aplicado
    anexo = resultado(pm.ESC_FLUIDO, par=pm.Parametros(ponta_escavadas=True,
                                                        anexo_j_fluido=True))
    ao = anexo.aoki
    assert ao.Rp == pytest.approx(ao.Rp_calculado) and ao.Rp > ao.Rl and not ao.limite_rp
    assert ao.padm == pytest.approx((ao.Rl + ao.Rp) / 2)
    assert any("Anexo J" in a for a in anexo.avisos)
    # a opção não muda os outros tipos: a hélice continua com Rp ≤ Rl
    helice = resultado(par=pm.Parametros(anexo_j_fluido=True))
    assert helice.aoki.Rp == pytest.approx(helice.aoki.Rl)


def test_referencia_da_regra_da_ponta_por_tipo():
    """A regra é da norma na hélice e na escavada com fluido; nos demais tipos marcados, é
    extensão a favor da segurança e o texto diz isso."""
    par = pm.Parametros(ponta_escavadas=True)
    assert resultado(par=par).aoki.limite_rp.endswith("(NBR 6122:2022, 8.2.1.2)")
    seco = resultado(pm.ESC_SECO, par=par)
    assert "estendida a favor da segurança" in seco.aoki.limite_rp
    assert any("estendida a favor da segurança" in a for a in seco.avisos)


def test_ponta_embutida_em_rocha_mais_que_um_diametro():
    """NBR 6122:2022, 8.2.1.2: embutimento em rocha maior que um diâmetro gera aviso."""
    camadas = [calc.Camada(0, 6, "Areia siltosa"), calc.Camada(6, 12, pm.ROCHA_ALTERADA)]
    spt = [calc.LeituraSPT(z, min(5 + 3 * z, 50)) for z in range(1, 12)]
    par = pm.Parametros()
    curta = calc.calcular(calc.Estaca(pm.RAIZ, 31, 6.2), camadas, spt, par)
    longa = calc.calcular(calc.Estaca(pm.RAIZ, 31, 7.0), camadas, spt, par)
    assert not any("mais que um diâmetro" in a for a in curta.avisos)
    assert any("mais que um diâmetro" in a and "8.2.1.2" in a for a in longa.avisos)


def test_tabela4_nbr_2022():
    """NBR 6122:2022, Tabela 4: classe e γc por tipo (agressividade I e II), linha C40 das
    agressividades III e IV e migração dos projetos gravados com a tabela de 2010."""
    par = pm.Parametros()
    esperado = {pm.HELICE: (30, 2.7, 0.4), pm.ESC_SECO: (25, 3.1, 0.4), pm.ESC_FLUIDO: (30, 2.7, 0.4),
                pm.STRAUSS: (20, 2.5, 0.4), pm.FRANKI: (20, 1.8, 0.4), pm.RAIZ: (20, 1.6, 0.4)}
    for tipo, (fck, gc, taxa) in esperado.items():
        t = par.tipos[tipo]
        assert (t["fck"], t["gama_c"], t["taxa_arm_min"]) == (fck, gc, taxa), tipo
    # escavada sem fluido com C40: vale 40/5,0 = 8,0 MPa (< 25/3,1 = 8,06)
    assert calc.fck_projeto(pm.ESC_SECO, 40.0, par) == (40.0, 5.0)
    assert calc.fck_projeto(pm.ESC_SECO, 30.0, par) == (25.0, 3.1)
    assert calc.fck_projeto(pm.HELICE, 35.0, par) == (30.0, 2.7)
    assert calc.fck_projeto(pm.PM_QUADRADA, 40.0, par) == (40.0, 1.4)
    # projeto antigo (NBR 2010) passa para a 2022; valores editados pelo usuário ficam
    antigo = pm.Parametros.de_dict({"tipos": {pm.HELICE: {"fck": 20.0, "gama_c": 1.8,
                                                          "taxa_arm_min": 0.5},
                                              pm.STRAUSS: {"fck": 18.0, "gama_c": 2.0}}})
    assert (antigo.tipos[pm.HELICE]["fck"], antigo.tipos[pm.HELICE]["gama_c"]) == (30.0, 2.7)
    assert antigo.tipos[pm.HELICE]["taxa_arm_min"] == 0.4
    assert (antigo.tipos[pm.STRAUSS]["fck"], antigo.tipos[pm.STRAUSS]["gama_c"]) == (18.0, 2.0)


SILTE = [calc.Camada(0, 20, "Silte argiloso")]
SPT_SILTE = [calc.LeituraSPT(z, 4 + z) for z in range(1, 21)]          # N = 5 a 24
AREIA = [calc.Camada(0, 20, "Areia siltosa")]


def test_sapata_hipotetica_conferida_a_mao():
    """NBR 6122:2022, 8.3 — hélice Ø40, ponta 12 m, 4 estacas a 1,0 m, silte argiloso (não
    drenado). Camada de suporte desde a superfície: f = 12 m, Df = 12 − 12/3 = 8 m. Contorno
    (eixos 1×1 m + seção): A = 1 + 4·0,4/2 + π·0,4²/4 = 1,9257 m²; B = 1,4 m e A/B < B →
    B = L = √A = 1,3877 m. NSPT médio de 8 a 9,3877 m: (13·1 + 14·0,3877)/1,3877 = 13,279;
    su = 132,79 kPa; Nc = (0,84 + 0,16)·mín[6·(1 + 0,2·8/1,3877); 9] = 9;
    Padm = 132,79·9·1,9257/3 = 767,2 kN (191,8 kN por estaca)."""
    r = calc.calcular(calc.Estaca(pm.HELICE, 40, 12, arranjo="4", espacamento=1.0), SILTE,
                      SPT_SILTE, pm.Parametros(), nivel_agua=5.0)
    sp = r.grupo.sapata
    assert (sp.f, sp.df) == (pytest.approx(12.0), pytest.approx(8.0))
    assert sp.area == pytest.approx(1.9257, abs=1e-4) and sp.B == sp.L == pytest.approx(1.3877, abs=1e-4)
    assert not sp.drenada and sp.n_b == pytest.approx(13.279, abs=1e-3)
    assert sp.Nc == pytest.approx(9.0) and sp.padm == pytest.approx(767.2, abs=0.5)
    # a sapata governa e o grupo fica limitado a ela
    assert "sapata hipotética" in r.grupo.governa
    assert r.padm_geotecnica == pytest.approx(sp.padm / 4)


def test_sapata_hipotetica_em_areia_e_nivel_dagua():
    """Areia (drenada): φ' = √(20·N) + 15°, fatores de Vesic e profundidade de Hansen; com o
    N.A. não informado (adotado na superfície), a capacidade é menor e há aviso."""
    spt = [calc.LeituraSPT(z, 10) for z in range(1, 21)]
    seco = calc.calcular(calc.Estaca(pm.HELICE, 40, 12, arranjo="4"), AREIA, spt,
                         pm.Parametros(), nivel_agua=30.0)
    sp = seco.grupo.sapata
    assert sp.drenada and sp.phi == pytest.approx(math.sqrt(200) + 15)
    t = math.tan(math.radians(sp.phi))
    assert sp.dq == pytest.approx(1 + 2 * t * (1 - math.sin(math.radians(sp.phi))) ** 2
                                  * math.atan(sp.df / sp.B))
    assert sp.q == pytest.approx(18 * sp.df)                 # acima do N.A.: tensão total
    sem_na = calc.calcular(calc.Estaca(pm.HELICE, 40, 12, arranjo="4"), AREIA, spt,
                           pm.Parametros())
    assert sem_na.grupo.sapata.padm < sp.padm
    assert any("nível d'água não informado" in a for a in sem_na.avisos)
    assert not any("nível d'água não informado" in a for a in seco.avisos)


def test_sapata_so_em_grupo():
    r = calc.calcular(calc.Estaca(pm.HELICE, 40, 12), SILTE, SPT_SILTE, pm.Parametros())
    assert r.grupo is None


def test_avisos_de_espacamento_e_execucao():
    """Moldadas in loco entre 2,5·D e 3·D: aviso (NBR 6122:2022, 8.3); regra de execução dos
    anexos: não executar vizinhas a menos de k·D em menos de 12 h (hélice: 5·D, Anexo N;
    escavada sem fluido: 3·D, Anexo I); pré-moldadas e Franki sem essa regra."""
    def avisos(tipo, s, dim=40):
        return calc.calcular(calc.Estaca(tipo, dim, 5, arranjo="4", espacamento=s), CAMADAS, SPT,
                             pm.Parametros()).avisos
    helice = avisos(pm.HELICE, 1.0)                                  # 2,5·D
    assert any("abaixo de 3·D" in a for a in helice)
    assert any("12 h" in a and "Anexo N" in a and "5·D" in a for a in helice)
    assert not any("12 h" in a for a in avisos(pm.HELICE, 2.0))      # 5·D
    seca = avisos(pm.ESC_SECO, 1.0)
    assert any("Anexo I" in a and "3·D" in a for a in seca)
    pm_av = avisos(pm.PM_QUADRADA, 0.75, dim=30)                     # 2,5·D
    assert not any("abaixo de 3·D" in a or "12 h" in a for a in pm_av)
    assert not any("abaixo de 3·D" in a for a in avisos(pm.HELICE, 1.2))   # 3·D


def test_so_a_raiz_embute_em_rocha_sa():
    """NBR 6122:2022: só a raiz tem procedimento de embutimento em rocha (Anexo K, K.3.2); a
    escavada com fluido tem ponta em rocha (Anexo J, J.3.3), apoiada no topo da rocha sã."""
    camadas = [calc.Camada(0, 3, "Argila arenosa"), calc.Camada(3, 8, "Silte arenoso"),
               calc.Camada(8, 16, pm.ROCHA_SA)]
    spt = [calc.LeituraSPT(z, min(3 + 2 * z, 50)) for z in range(1, 17)]
    par = pm.Parametros()
    assert [t for t in pm.TIPOS if par.tipos[t]["em_rocha_sa"]] == [pm.RAIZ]
    helice = calc.calcular(calc.Estaca(pm.HELICE, 40, 15), camadas, spt, par)
    aviso = next(a for a in helice.avisos if "não penetra rocha sã" in a)
    assert "estaca raiz" in aviso and "fluido" not in aviso
    fluido = calc.calcular(calc.Estaca(pm.ESC_FLUIDO, 60, 15), camadas, spt, par)
    assert fluido.estaca.ponta == 8 and fluido.ponta_informada == 15
    raiz = calc.calcular(calc.Estaca(pm.RAIZ, 31, 10), camadas, spt, par)
    assert raiz.estaca.ponta == 10
    assert any("a favor da segurança" in a and "Rp ≤ Rl" in a for a in helice.avisos)
    # projeto antigo, gravado quando a escavada com fluido penetrava rocha sã
    antigo = pm.Parametros.de_dict({"tipos": {pm.ESC_FLUIDO: {"em_rocha_sa": True}}})
    assert antigo.tipos[pm.ESC_FLUIDO]["em_rocha_sa"] is False


def test_bloco_envolvente_com_limite_da_ponta_e_excentricidade():
    """O bloco envolvente usa o mesmo limite de ponta das estacas (hélice: Rp ≤ Rl, NBR
    6122:2022, 8.2.1.2); estaca isolada ou em linha recebe o aviso de excentricidade
    executiva (8.5.6.1); bloco 2×2 não."""
    g = resultado(arranjo="4", par=pm.Parametros()).grupo
    assert g.Rp_aoki == pytest.approx(g.Rl_aoki) and g.Rp_decourt <= g.Rl_decourt + 1e-9
    raiz = resultado(pm.RAIZ, arranjo="4", par=pm.Parametros()).grupo   # sem a regra da NBR
    assert raiz.Rp_aoki > raiz.Rl_aoki
    assert any("8.5.6.1" in a for a in resultado(par=pm.Parametros()).avisos)
    assert any("8.5.6.1" in a for a in resultado(arranjo="2", par=pm.Parametros()).avisos)
    assert not any("8.5.6.1" in a for a in resultado(arranjo="4", par=pm.Parametros()).avisos)


def test_percentual_da_ponta_do_projetista():
    """Ponta reduzida pelo projetista a uma parcela do valor calculado, em cada método.
    Sem a regra da NBR (par_ref): Aoki Rp = 565,49 → 25 % = 141,37 kN; Décourt 236,25 → 59,06;
    Teixeira 339,29 → 84,82."""
    r = resultado(ponta_pct=25.0)
    assert r.aoki.Rp == pytest.approx(141.37, abs=0.01)
    assert r.aoki.Rp_calculado == pytest.approx(565.49, abs=0.01)
    assert r.decourt.Rp == pytest.approx(59.06, abs=0.01)
    assert r.teixeira.Rp == pytest.approx(84.82, abs=0.01)
    assert all("25 % do calculado" in m.limite_rp for m in calc.metodos_de(r).values())
    assert any("reduzida pelo projetista" in a for a in r.avisos)
    assert r.padm_geotecnica < resultado().padm_geotecnica
    # 0 %: só o atrito
    zero = resultado(ponta_pct=0.0)
    assert all(m.Rp == 0 for m in calc.metodos_de(zero).values())
    # 100 %: igual ao padrão, sem aviso
    cheio = resultado(ponta_pct=100.0)
    assert cheio.aoki.Rp == pytest.approx(565.49, abs=0.01) and not cheio.aoki.limite_rp
    assert not any("reduzida pelo projetista" in a for a in cheio.avisos)


def test_percentual_da_ponta_com_limite_da_norma():
    """Com Rp ≤ Rl (NBR 6122:2022): prevalece o menor entre a parcela e o limite.
    Aoki: 80 % de 565,49 = 452,39 > Rl = 200,18 → governa a norma; 25 % = 141,37 < 200,18 →
    governa o projetista, com o limite citado como atendido."""
    oitenta = resultado(par=pm.Parametros(), ponta_pct=80.0)
    assert oitenta.aoki.Rp == pytest.approx(200.18, abs=0.01)
    assert "NBR 6122:2022" in oitenta.aoki.limite_rp
    quarto = resultado(par=pm.Parametros(), ponta_pct=25.0)
    assert quarto.aoki.Rp == pytest.approx(141.37, abs=0.01)
    assert "25 % do calculado" in quarto.aoki.limite_rp and "atendido" in quarto.aoki.limite_rp


def test_percentual_da_ponta_no_efeito_de_grupo():
    cheio = resultado(arranjo="4")
    metade = resultado(arranjo="4", ponta_pct=50.0)
    assert metade.grupo.ruptura_grupo < cheio.grupo.ruptura_grupo


def test_armadura_minima_prioriza_menos_barras():
    from estructo.fundacoes.estacas.fundacalc import armadura as arm
    r, cg = resultado(), arm.Cargas(my=150.0)

    def atende(a):
        ra = arm.verificar(r, a, par_ref(), cg)
        return all(v.ok for v in ra.verificacoes if not v.item.startswith(arm._FORA_DO_ARRANJO))

    m = arm.armadura_minima(r, arm.Armadura(), par_ref(), cg)
    assert m is not None and atende(m) and m.as_cm2 > 6 * math.pi * 1.25 ** 2 / 4
    assert (m.phi_t_mm, m.s_cm) == arm.ESTRIBOS[m.phi_l_mm]
    # nenhum arranjo com menos barras atende e, com o mesmo número, nenhuma bitola menor
    for b, (t, s) in arm.ESTRIBOS.items():
        for n in range(6, m.n_barras + 1):
            if n < m.n_barras or b < m.phi_l_mm:
                assert not atende(arm.Armadura(n, b, t, s))


